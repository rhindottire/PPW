"""Build directed paper-to-paper citation graph and weighted co-citation network."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
import networkx as nx
import numpy as np
from scipy import sparse

from scripts.slr_common import read_csv_rows, write_csv_rows

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _short_label(title: str, year: str, max_len: int = 34) -> str:
    """Build compact human-readable node label for network plots and heatmaps."""
    clean = " ".join(title.split())
    if len(clean) > max_len:
        clean = clean[: max_len - 1].rstrip() + "…"
    return f"{clean} ({year})" if year else clean


_GENERAL_METHOD_PATTERNS = (
    "bleu",
    "attention is all you need",
    "adam:",
    "rdrop",
    "r-drop",
    "dropout",
    "connectionist temporal classification",
    "bert:",
    "roberta",
    "vicuna",
    "alpaca",
    "llama",
    "long short-term memory",
    "lstm",
    "conformer",
    "hifi-gan",
    "wav2vec",
    "understanding back-translation",
    "neural machine translation by jointly learning",
    "sequence to sequence learning",
)


_TOPICAL_OVERRIDE_PATTERNS = (
    "madurese",
    "indonesian",
    "speech-to-speech",
    "unwritten language",
    "hokkien",
    "punjabi",
)


def classify_work_category(title: str) -> str:
    """Separate topical domain works from general methodological/evaluation works."""
    lower = title.lower()
    if any(pat in lower for pat in _TOPICAL_OVERRIDE_PATTERNS):
        return "topical_domain"
    for pat in _GENERAL_METHOD_PATTERNS:
        if pat in lower:
            return "methodological_general"
    return "topical_domain"


def summarize_cluster_theme(cluster_rows: list[dict[str, Any]]) -> str:
    """Assign an interpretable research theme label from top cluster titles."""
    blob = " ".join(str(r.get("title", "")).lower() for r in cluster_rows[:8])
    themes: list[tuple[str, tuple[str, ...]]] = [
        (
            "Indonesian & Madurese Low-Resource MT",
            ("madurese", "nusax", "indonlu", "indonesian", "nusawrites"),
        ),
        (
            "Transformer & Evaluation Metrics",
            (
                "attention is all you need",
                "bleu: a method",
                "listen and translate",
                "connectionist temporal classification",
            ),
        ),
        (
            "Speech Benchmarks & Large-Scale ASR",
            (
                "must-c",
                "common voice",
                "robust speech recognition",
                "librispeech",
                "a call for clarity",
            ),
        ),
        (
            "Direct & Discrete-Unit S2ST",
            (
                "translatotron",
                "speech-to-speech",
                "textless",
                "unwritten language",
                "direct speech to speech",
            ),
        ),
        (
            "Self-Supervised & Multilingual Pre-Training",
            (
                "wav2vec 2.0",
                "w2v-bert",
                "multilingual denoising",
                "covost",
                "xlmr",
            ),
        ),
        (
            "Multimodal LLM & Speech-Text Transfer",
            (
                "making llms",
                "blsp",
                "bootstrapping language-speech",
                "direct punjabi",
                "sign languages",
            ),
        ),
        (
            "Whisper, S2TT & Back-Translation",
            (
                "whisper",
                "weak supervision",
                "iwslt",
                "back-translation",
                "back translation",
                "speech-to-text",
            ),
        ),
        (
            "Multilingual Speech & NMT",
            (
                "transfer learning",
                "multilingual neural machine",
                "multilinguality",
                "pivot",
            ),
        ),
    ]
    best_theme = ""
    best_score = 0
    for theme_name, keywords in themes:
        score = sum(blob.count(k) for k in keywords)
        if score > best_score:
            best_score = score
            best_theme = theme_name
    if best_theme:
        return best_theme
    words = [
        w
        for w in "".join(ch if ch.isalnum() else " " for ch in blob).split()
        if len(w) >= 4
    ]
    top_words = [w for w, _ in Counter(words).most_common(3)]
    return (
        " / ".join(w.capitalize() for w in top_words)
        if top_words
        else "Auxiliary Cluster"
    )


def build_citation_graph(
    corpus_rows: list[dict[str, str]],
    edge_rows: list[dict[str, str]],
) -> tuple[nx.DiGraph, dict[str, str]]:
    """Construct directed graph G=(V, E) where edge (u, v) means paper u cites v."""
    graph = nx.DiGraph()
    corpus_key_by_pid: dict[str, str] = {}

    for row in corpus_rows:
        pid = row["paper_id"]
        oa_id = (row.get("openalex_id") or "").strip()
        node_id = oa_id if oa_id else pid
        corpus_key_by_pid[pid] = node_id
        graph.add_node(
            node_id,
            paper_id=pid,
            title=row.get("title", ""),
            year=row.get("year", ""),
            venue=row.get("journal", ""),
            doi=row.get("doi", ""),
            arxiv_id=row.get("arxiv_id", ""),
            track=row.get("track", ""),
            role="corpus",
        )

    for erow in edge_rows:
        src_pid = erow["source_paper_id"]
        src_id = (
            corpus_key_by_pid.get(src_pid) or erow.get("source_openalex_id") or src_pid
        )
        tgt_id = erow["target_id"]
        if not src_id or not tgt_id or src_id == tgt_id:
            continue

        if tgt_id not in graph:
            graph.add_node(
                tgt_id,
                paper_id="",
                title=erow.get("target_title", ""),
                year=erow.get("target_year", ""),
                venue=erow.get("target_venue", ""),
                doi=erow.get("target_doi", ""),
                arxiv_id=erow.get("target_arxiv_id", ""),
                track="",
                role="reference",
            )
        elif graph.nodes[tgt_id].get("role") == "corpus":
            graph.nodes[tgt_id]["role"] = "corpus+reference"

        graph.add_edge(
            src_id,
            tgt_id,
            extraction_method=erow.get("extraction_method", ""),
        )

    return graph, corpus_key_by_pid


def _project_bipartite_graph(
    graph: nx.DiGraph,
    node_ids: list[str],
    neighbors_by_node: dict[str, set[str]],
    *,
    min_weight: int,
    fallback_to_one: bool = True,
) -> dict[str, Any]:
    """Project bipartite node->neighbor sets into a weighted undirected graph and communities."""
    n_nodes = len(node_ids)
    all_neighbors = sorted(
        {nb for n in node_ids for nb in neighbors_by_node.get(n, set())}
    )
    if n_nodes < 2 or not all_neighbors:
        return {
            "graph": nx.Graph(),
            "pairs": [],
            "nodes": [],
            "clusters": [],
            "effective_min_weight": min_weight,
            "modularity": 0.0,
            "matrix_shape": [n_nodes, len(all_neighbors)],
        }

    nb_idx = {nb: j for j, nb in enumerate(all_neighbors)}
    rows_i: list[int] = []
    cols_j: list[int] = []
    for i, nid in enumerate(node_ids):
        for nb in neighbors_by_node.get(nid, set()):
            rows_i.append(i)
            cols_j.append(nb_idx[nb])

    mat = sparse.csr_matrix(
        (np.ones(len(rows_i), dtype=np.int32), (rows_i, cols_j)),
        shape=(n_nodes, len(all_neighbors)),
    )
    proj = (mat @ mat.T).tocoo()

    raw_pairs: list[tuple[str, str, int]] = []
    for i, j, val in zip(proj.row, proj.col, proj.data, strict=True):
        if int(i) < int(j) and int(val) > 0:
            raw_pairs.append((node_ids[int(i)], node_ids[int(j)], int(val)))

    effective_min = min_weight
    filtered_pairs = [p for p in raw_pairs if p[2] >= effective_min]
    if fallback_to_one and len(filtered_pairs) < 5 and effective_min > 1:
        effective_min = 1
        filtered_pairs = raw_pairs

    proj_graph = nx.Graph()
    pair_rows: list[dict[str, Any]] = []
    for node_a, node_b, weight in sorted(
        filtered_pairs, key=lambda x: (-x[2], x[0], x[1])
    ):
        deg_a = len(neighbors_by_node[node_a])
        deg_b = len(neighbors_by_node[node_b])
        salton = weight / math.sqrt(deg_a * deg_b) if deg_a and deg_b else 0.0
        union_sz = deg_a + deg_b - weight
        jaccard = weight / union_sz if union_sz > 0 else 0.0
        shared = sorted(neighbors_by_node[node_a] & neighbors_by_node[node_b])

        meta_a = dict(graph.nodes[node_a])
        meta_b = dict(graph.nodes[node_b])
        for nid, meta, deg in ((node_a, meta_a, deg_a), (node_b, meta_b, deg_b)):
            if nid not in proj_graph:
                proj_graph.add_node(
                    nid,
                    paper_id=str(meta.get("paper_id", "")),
                    title=str(meta.get("title", "")),
                    year=str(meta.get("year", "")),
                    venue=str(meta.get("venue", "")),
                    doi=str(meta.get("doi", "")),
                    track=str(meta.get("track", "")),
                    role=str(meta.get("role", "reference")),
                    degree_base=deg,
                )
        proj_graph.add_edge(
            node_a,
            node_b,
            weight=weight,
            salton_cosine=round(salton, 4),
            jaccard=round(jaccard, 4),
        )
        pair_rows.append(
            {
                "node_a_id": node_a,
                "node_a_paper_id": str(meta_a.get("paper_id", "")),
                "node_a_title": str(meta_a.get("title", "")),
                "node_a_year": str(meta_a.get("year", "")),
                "node_a_venue": str(meta_a.get("venue") or "").strip(),
                "node_a_base_degree": deg_a,
                "node_b_id": node_b,
                "node_b_paper_id": str(meta_b.get("paper_id", "")),
                "node_b_title": str(meta_b.get("title", "")),
                "node_b_year": str(meta_b.get("year", "")),
                "node_b_venue": str(meta_b.get("venue") or "").strip(),
                "node_b_base_degree": deg_b,
                "weight": weight,
                "salton_cosine": round(salton, 4),
                "jaccard_similarity": round(jaccard, 4),
                "shared_neighbors": ";".join(shared),
            }
        )

    node_rows: list[dict[str, Any]] = []
    cluster_rows: list[dict[str, Any]] = []
    modularity_score = 0.0
    if proj_graph.number_of_nodes() > 0:
        deg_cent = {
            str(k): float(v) for k, v in nx.degree_centrality(proj_graph).items()
        }
        btw_cent = {
            str(k): float(v)
            for k, v in nx.betweenness_centrality(proj_graph, weight=None).items()
        }
        communities = sorted(
            nx.community.louvain_communities(proj_graph, weight="weight", seed=42),
            key=len,
            reverse=True,
        )
        if proj_graph.number_of_edges() > 0 and communities:
            modularity_score = float(
                nx.community.modularity(proj_graph, communities, weight="weight")
            )
        comm_map: dict[str, int] = {}
        for cid, comm in enumerate(communities, start=1):
            for node in comm:
                comm_map[str(node)] = cid

        for raw_nid in proj_graph.nodes():
            nid = str(raw_nid)
            data = dict(proj_graph.nodes[raw_nid])
            w_deg = sum(
                int(edge_d.get("weight", 1))
                for _, _, edge_d in proj_graph.edges(raw_nid, data=True)
            )
            node_rows.append(
                {
                    "node_id": nid,
                    "paper_id": str(data.get("paper_id", "")),
                    "title": str(data.get("title", "")),
                    "year": str(data.get("year", "")),
                    "venue": str(data.get("venue", "")),
                    "doi": str(data.get("doi", "")),
                    "track": str(data.get("track", "")),
                    "role": str(data.get("role", "")),
                    "base_degree": int(data.get("degree_base", 0)),
                    "proj_degree": int(proj_graph.degree(raw_nid)),
                    "weighted_degree": w_deg,
                    "degree_centrality": round(deg_cent.get(nid, 0.0), 4),
                    "betweenness_centrality": round(btw_cent.get(nid, 0.0), 4),
                    "community_id": comm_map.get(nid, 0),
                }
            )
        node_rows.sort(
            key=lambda r: (-int(r["weighted_degree"]), -int(r["base_degree"]))
        )

        by_comm: dict[int, list[dict[str, Any]]] = {}
        for row in node_rows:
            by_comm.setdefault(int(row["community_id"]), []).append(row)
        for cid, members in sorted(by_comm.items()):
            cluster_rows.append(
                {
                    "community_id": cid,
                    "theme_name": summarize_cluster_theme(members),
                    "node_count": len(members),
                    "lead_paper": members[0]["title"],
                    "lead_year": members[0]["year"],
                    "top_members": " | ".join(
                        f"{m['title'][:42]} ({m['year']})" for m in members[:5]
                    ),
                }
            )

    return {
        "graph": proj_graph,
        "pairs": pair_rows,
        "nodes": node_rows,
        "clusters": cluster_rows,
        "effective_min_weight": effective_min,
        "modularity": round(modularity_score, 4),
        "matrix_shape": [n_nodes, len(all_neighbors)],
    }


def compute_cocitation_analysis(
    graph: nx.DiGraph,
    *,
    min_in_degree: int = 2,
    min_cocite: int = 2,
    fallback_to_one: bool = True,
) -> dict[str, Any]:
    """Compute sparse co-citation matrix C = A^T A, metrics, and community clusters."""
    citing_nodes = sorted(str(n) for n, d in graph.out_degree() if d > 0)
    cited_nodes = sorted(str(n) for n, d in graph.in_degree() if d >= min_in_degree)
    if fallback_to_one and len(cited_nodes) < 2:
        cited_nodes = sorted(str(n) for n, d in graph.in_degree() if d >= 1)

    citers_by_target: dict[str, set[str]] = {n: set() for n in cited_nodes}
    cited_set = set(cited_nodes)
    for u, v in graph.edges():
        su, sv = str(u), str(v)
        if sv in cited_set:
            pid = str(graph.nodes[su].get("paper_id") or su)
            citers_by_target[sv].add(pid)

    proj = _project_bipartite_graph(
        graph,
        cited_nodes,
        citers_by_target,
        min_weight=min_cocite,
        fallback_to_one=fallback_to_one,
    )

    venue_pair_counter: Counter[tuple[str, str]] = Counter()
    cocite_pairs: list[dict[str, Any]] = []
    for row in proj["pairs"]:
        va, vb = row["node_a_venue"], row["node_b_venue"]
        if va and vb:
            v1, v2 = sorted([va, vb])
            venue_pair_counter[(v1, v2)] += int(row["weight"])
        cocite_pairs.append(
            {
                "paper_a_id": row["node_a_id"],
                "paper_a_title": row["node_a_title"],
                "paper_a_year": row["node_a_year"],
                "paper_a_venue": va,
                "paper_a_in_degree": row["node_a_base_degree"],
                "paper_b_id": row["node_b_id"],
                "paper_b_title": row["node_b_title"],
                "paper_b_year": row["node_b_year"],
                "paper_b_venue": vb,
                "paper_b_in_degree": row["node_b_base_degree"],
                "cocitation_count": row["weight"],
                "salton_cosine": row["salton_cosine"],
                "jaccard_similarity": row["jaccard_similarity"],
                "shared_citing_papers": row["shared_neighbors"],
            }
        )

    cocite_nodes = [
        {
            "node_id": r["node_id"],
            "title": r["title"],
            "year": r["year"],
            "venue": r["venue"],
            "doi": r["doi"],
            "role": r["role"],
            "work_category": classify_work_category(r["title"]),
            "in_degree": r["base_degree"],
            "cocitation_degree": r["proj_degree"],
            "weighted_cocitation": r["weighted_degree"],
            "degree_centrality": r["degree_centrality"],
            "betweenness_centrality": r["betweenness_centrality"],
            "community_id": r["community_id"],
        }
        for r in proj["nodes"]
    ]
    for r in cocite_nodes:
        cocite_graph = proj["graph"]
        if r["node_id"] in cocite_graph:
            cocite_graph.nodes[r["node_id"]]["in_degree"] = r["in_degree"]

    venue_rows = [
        {"venue_a": va, "venue_b": vb, "cocitation_weight": cnt}
        for (va, vb), cnt in venue_pair_counter.most_common(50)
    ]

    return {
        "cocite_graph": proj["graph"],
        "pairs": cocite_pairs,
        "nodes": cocite_nodes,
        "clusters": proj["clusters"],
        "venue_pairs": venue_rows,
        "effective_min_cocite": proj["effective_min_weight"],
        "modularity": proj["modularity"],
        "matrix_shape": [len(citing_nodes), len(cited_nodes)],
    }


def compute_bibliographic_coupling(
    graph: nx.DiGraph,
    *,
    min_shared_refs: int = 3,
    fallback_to_one: bool = True,
) -> dict[str, Any]:
    """Compute bibliographic coupling B = A A^T linking corpus papers by shared references."""
    corpus_citing = sorted(
        str(n)
        for n, d in graph.nodes(data=True)
        if "corpus" in str(dict(d).get("role", "")) and int(graph.out_degree(n)) > 0
    )
    refs_by_paper: dict[str, set[str]] = {
        nid: {str(v) for _, v in graph.out_edges(nid)} for nid in corpus_citing
    }
    proj = _project_bipartite_graph(
        graph,
        corpus_citing,
        refs_by_paper,
        min_weight=min_shared_refs,
        fallback_to_one=fallback_to_one,
    )
    coupling_pairs = [
        {
            "paper_a_id": r["node_a_paper_id"] or r["node_a_id"],
            "paper_a_node": r["node_a_id"],
            "paper_a_title": r["node_a_title"],
            "paper_a_year": r["node_a_year"],
            "paper_a_out_degree": r["node_a_base_degree"],
            "paper_b_id": r["node_b_paper_id"] or r["node_b_id"],
            "paper_b_node": r["node_b_id"],
            "paper_b_title": r["node_b_title"],
            "paper_b_year": r["node_b_year"],
            "paper_b_out_degree": r["node_b_base_degree"],
            "shared_refs_count": r["weight"],
            "salton_cosine": r["salton_cosine"],
            "jaccard_similarity": r["jaccard_similarity"],
            "shared_ref_ids": r["shared_neighbors"],
        }
        for r in proj["pairs"]
    ]
    coupling_nodes = [
        {
            "node_id": r["node_id"],
            "paper_id": r["paper_id"],
            "title": r["title"],
            "year": r["year"],
            "venue": r["venue"],
            "track": r["track"],
            "work_category": classify_work_category(r["title"]),
            "out_degree": r["base_degree"],
            "coupling_degree": r["proj_degree"],
            "weighted_coupling": r["weighted_degree"],
            "degree_centrality": r["degree_centrality"],
            "betweenness_centrality": r["betweenness_centrality"],
            "community_id": r["community_id"],
        }
        for r in proj["nodes"]
    ]
    return {
        "coupling_graph": proj["graph"],
        "pairs": coupling_pairs,
        "nodes": coupling_nodes,
        "clusters": proj["clusters"],
        "effective_min_shared": proj["effective_min_weight"],
        "modularity": proj["modularity"],
    }


def run_sensitivity_sweep(
    graph: nx.DiGraph,
    thresholds: list[tuple[int, int]] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate co-citation graph stability across (min_in_degree k, min_cocite w)."""
    grid = thresholds or [(2, 2), (3, 2), (3, 3), (5, 3), (5, 5)]
    results: list[dict[str, Any]] = []
    for min_k, min_w in grid:
        res = compute_cocitation_analysis(
            graph, min_in_degree=min_k, min_cocite=min_w, fallback_to_one=False
        )
        g = res["cocite_graph"]
        top_pair = res["pairs"][0] if res["pairs"] else None
        results.append(
            {
                "min_citations_k": min_k,
                "min_cocite_w": min_w,
                "nodes": g.number_of_nodes(),
                "edges": g.number_of_edges(),
                "density": round(float(nx.density(g)), 4)
                if g.number_of_nodes() > 1
                else 0.0,
                "communities": len(res["clusters"]),
                "modularity": res["modularity"],
                "top_pair_weight": int(top_pair["cocitation_count"]) if top_pair else 0,
            }
        )
    return results


def summarize_descriptive_stats(
    corpus_rows: list[dict[str, str]],
    edge_rows: list[dict[str, str]],
) -> dict[str, Any]:
    """Compute publication year trend and reference year distribution per PPTX Slide 15."""
    pub_years = Counter(
        str(r.get("year") or "").strip()
        for r in corpus_rows
        if str(r.get("year") or "").strip()
    )
    ref_years = Counter(
        str(r.get("target_year") or "").strip()
        for r in edge_rows
        if str(r.get("target_year") or "").strip().isdigit()
    )
    ref_bins = {
        "<=2010": sum(c for y, c in ref_years.items() if int(y) <= 2010),
        "2011-2015": sum(c for y, c in ref_years.items() if 2011 <= int(y) <= 2015),
        "2016-2018": sum(c for y, c in ref_years.items() if 2016 <= int(y) <= 2018),
        "2019-2021": sum(c for y, c in ref_years.items() if 2019 <= int(y) <= 2021),
        "2022-2026": sum(c for y, c in ref_years.items() if 2022 <= int(y) <= 2026),
    }
    venue_counts = Counter(
        str(r.get("journal") or "").strip()
        for r in corpus_rows
        if str(r.get("journal") or "").strip()
    )
    author_counts = Counter(
        a.strip()
        for r in corpus_rows
        for a in str(r.get("authors") or "").split(";")
        if a.strip()
    )
    return {
        "corpus_by_year": dict(sorted(pub_years.items())),
        "references_by_period": ref_bins,
        "top_corpus_venues": [
            {"venue": v, "count": c} for v, c in venue_counts.most_common(10)
        ],
        "top_corpus_authors": [
            {"author": a, "count": c} for a, c in author_counts.most_common(10)
        ],
    }


def _draw_cluster_network(
    graph: nx.Graph,
    node_rows: list[dict[str, Any]],
    out_path: Path,
    title: str,
    *,
    size_key: str,
    clusters: list[dict[str, Any]] | None = None,
) -> None:
    """Render a publication-quality cluster network PNG from a projected graph."""
    if graph.number_of_nodes() == 0 or not node_rows:
        return
    top_ids = [r["node_id"] for r in node_rows[:30]]
    sub = graph.subgraph(top_ids).copy()
    if sub.number_of_nodes() < 2:
        return

    fig, ax = plt.subplots(figsize=(13, 8.5), dpi=160)
    pos = nx.spring_layout(
        sub,
        seed=42,
        weight="weight",
        k=1.9 / math.sqrt(sub.number_of_nodes()),
        iterations=80,
    )
    comm_by_id = {r["node_id"]: int(r["community_id"]) for r in node_rows}
    size_by_id = {r["node_id"]: int(r.get(size_key, 1) or 1) for r in node_rows}
    theme_by_id = {
        int(c["community_id"]): str(c.get("theme_name", "")).strip()
        for c in (clusters or [])
    }
    palette = [
        "#1f77b4",
        "#ff7f0e",
        "#2ca02c",
        "#d62728",
        "#9467bd",
        "#8c564b",
        "#e377c2",
        "#17becf",
    ]
    node_colors = [
        palette[(comm_by_id.get(str(n), 1) - 1) % len(palette)] for n in sub.nodes()
    ]
    node_sizes = [160 + 55 * min(size_by_id.get(str(n), 1), 30) for n in sub.nodes()]
    edge_widths = [
        0.45 + 0.45 * float(d.get("weight", 1)) for _, _, d in sub.edges(data=True)
    ]

    nx.draw_networkx_edges(
        sub, pos, ax=ax, width=edge_widths, alpha=0.20, edge_color="#64748b"
    )
    nx.draw_networkx_nodes(
        sub,
        pos,
        ax=ax,
        node_size=node_sizes,
        node_color=node_colors,
        edgecolors="#0f172a",
        linewidths=0.9,
        alpha=0.93,
    )
    label_ids = [nid for nid in top_ids[:18] if nid in sub]
    labels = {
        n: _short_label(
            str(sub.nodes[n].get("title", n)), str(sub.nodes[n].get("year", "")), 24
        )
        for n in label_ids
    }
    nx.draw_networkx_labels(
        sub,
        pos,
        labels=labels,
        ax=ax,
        font_size=7.5,
        font_weight="bold",
        bbox={
            "boxstyle": "round,pad=0.18",
            "fc": "white",
            "ec": "none",
            "alpha": 0.82,
        },
    )
    seen_comms = sorted({comm_by_id.get(str(n), 1) for n in sub.nodes()})
    for cid in seen_comms:
        theme = theme_by_id.get(cid, "")
        label = f"Cluster {cid}: {theme}" if theme else f"Cluster {cid}"
        ax.scatter(
            [],
            [],
            c=palette[(cid - 1) % len(palette)],
            s=110,
            label=label,
            edgecolors="#0f172a",
        )
    ax.legend(loc="upper left", frameon=True, fontsize=8.5, title="Communities")
    ax.margins(0.18)
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def render_cocitation_figures(
    cocite_graph: nx.Graph,
    node_rows: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
    out_dir: Path,
    clusters: list[dict[str, Any]] | None = None,
) -> None:
    """Render publication-quality co-citation cluster and heatmap PNG figures."""
    if cocite_graph.number_of_nodes() == 0 or not node_rows:
        return

    _draw_cluster_network(
        cocite_graph,
        node_rows,
        out_dir / "fig_cocitation_network.png",
        "S2ST & Low-Resource MT Co-Citation Cluster Network (Top 30 Nodes)",
        size_key="in_degree",
        clusters=clusters,
    )

    top_heat = node_rows[:15]
    if len(top_heat) >= 3 and pair_rows:
        ids = [r["node_id"] for r in top_heat]
        idx_map = {nid: idx for idx, nid in enumerate(ids)}
        mat = np.zeros((len(ids), len(ids)), dtype=int)
        for pr in pair_rows:
            a, b, w = pr["paper_a_id"], pr["paper_b_id"], int(pr["cocitation_count"])
            if a in idx_map and b in idx_map:
                ia, ib = idx_map[a], idx_map[b]
                mat[ia, ib] = w
                mat[ib, ia] = w

        short_labels = [_short_label(r["title"], r["year"], 32) for r in top_heat]
        fig, ax = plt.subplots(figsize=(10.5, 8.5), dpi=160)
        im = ax.imshow(mat, cmap="YlGnBu", aspect="auto")
        ax.set_xticks(range(len(short_labels)))
        ax.set_yticks(range(len(short_labels)))
        ax.set_xticklabels(short_labels, rotation=45, ha="right", fontsize=8)
        ax.set_yticklabels(short_labels, fontsize=8)
        for r_i in range(len(ids)):
            for c_i in range(len(ids)):
                val = mat[r_i, c_i]
                if val > 0:
                    color = "white" if val > mat.max() * 0.55 else "#0f172a"
                    ax.text(
                        c_i,
                        r_i,
                        str(val),
                        ha="center",
                        va="center",
                        color=color,
                        fontsize=7.5,
                    )
        fig.colorbar(im, ax=ax, label="Shared Citing Papers (Co-Citation Count)")
        ax.set_title(
            "Top 15 Co-Cited Papers Matrix (Low-Resource S2ST & MT)",
            fontsize=12,
            fontweight="bold",
        )
        fig.tight_layout()
        fig.savefig(out_dir / "fig_cocitation_heatmap.png", dpi=160)
        plt.close(fig)


def render_directed_citation_figures(
    cite_graph: nx.DiGraph,
    top_cited: list[dict[str, Any]],
    out_dir: Path,
) -> None:
    """Render two-panel directed paper-to-paper citation graph (bipartite + internal)."""
    if cite_graph.number_of_edges() == 0 or not top_cited:
        return

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.5, 8.5), dpi=160)

    # Panel A: Layered directed view (Selected Corpus Papers -> Top 10 Cited Works)
    top_targets = [str(r["node_id"]) for r in top_cited[:10]]
    target_set = set(top_targets)

    t1_citers: list[tuple[int, str]] = []
    t2_citers: list[tuple[int, str]] = []
    for raw_n in cite_graph.nodes():
        nid = str(raw_n)
        ndata = dict(cite_graph.nodes[raw_n])
        if "corpus" not in str(ndata.get("role", "")) or nid in target_set:
            continue
        hits = sum(1 for _, v in cite_graph.out_edges(raw_n) if str(v) in target_set)
        if hits == 0:
            continue
        track = str(ndata.get("track", ""))
        if "track2" in track:
            t2_citers.append((hits, nid))
        else:
            t1_citers.append((hits, nid))

    t1_citers.sort(key=lambda x: (-x[0], x[1]))
    t2_citers.sort(key=lambda x: (-x[0], x[1]))
    selected_citers = [n for _, n in t1_citers[:8]] + [n for _, n in t2_citers[:5]]

    bipartite_nodes = selected_citers + top_targets
    sub_a = cite_graph.subgraph(bipartite_nodes).copy()
    sub_a_edges = [
        (u, v)
        for u, v in sub_a.edges()
        if str(u) in set(selected_citers) and str(v) in target_set
    ]

    pos_a: dict[str, tuple[float, float]] = {}
    for idx, cid in enumerate(selected_citers):
        y = 1.0 - (idx / max(1, len(selected_citers) - 1))
        pos_a[cid] = (0.0, y)
    for idx, tid in enumerate(top_targets):
        y = 1.0 - (idx / max(1, len(top_targets) - 1))
        pos_a[tid] = (1.0, y)

    for u, v in sub_a_edges:
        ux, uy = pos_a[str(u)]
        vx, vy = pos_a[str(v)]
        is_t2 = "track2" in str(cite_graph.nodes[u].get("track", ""))
        ax1.annotate(
            "",
            xy=(vx - 0.03, vy),
            xytext=(ux + 0.03, uy),
            arrowprops={
                "arrowstyle": "-|>",
                "color": "#f59e0b" if is_t2 else "#0ea5e9",
                "alpha": 0.48 if is_t2 else 0.30,
                "lw": 1.3 if is_t2 else 0.9,
                "connectionstyle": "arc3,rad=0.06",
            },
        )

    for cid in selected_citers:
        x, y = pos_a[cid]
        cdata = dict(cite_graph.nodes[cid])
        is_t2 = "track2" in str(cdata.get("track", ""))
        color = "#f59e0b" if is_t2 else "#0ea5e9"
        ax1.scatter([x], [y], s=140, c=color, edgecolors="#0f172a", zorder=4)
        lbl = f"{cdata.get('paper_id', cid)}: " + _short_label(
            str(cdata.get("title", "")), str(cdata.get("year", "")), 28
        )
        ax1.text(
            x - 0.04,
            y,
            lbl,
            ha="right",
            va="center",
            fontsize=7.5,
            fontweight="bold" if is_t2 else "normal",
        )

    for tid in top_targets:
        x, y = pos_a[tid]
        tdata = dict(cite_graph.nodes[tid])
        in_deg = int(cite_graph.in_degree(tid))
        ax1.scatter(
            [x], [y], s=150 + 8 * in_deg, c="#ef4444", edgecolors="#0f172a", zorder=4
        )
        lbl = f"[{in_deg}] " + _short_label(
            str(tdata.get("title", "")), str(tdata.get("year", "")), 30
        )
        ax1.text(
            x + 0.04, y, lbl, ha="left", va="center", fontsize=7.5, fontweight="bold"
        )

    ax1.scatter(
        [],
        [],
        c="#0ea5e9",
        s=90,
        label="Track 1: S2ST Low-Resource",
        edgecolors="#0f172a",
    )
    ax1.scatter(
        [],
        [],
        c="#f59e0b",
        s=90,
        label="Track 2: Madurese MT/NLP",
        edgecolors="#0f172a",
    )
    ax1.scatter(
        [], [], c="#ef4444", s=90, label="Top Cited Reference", edgecolors="#0f172a"
    )
    ax1.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, -0.07),
        ncol=3,
        fontsize=8,
        frameon=True,
    )
    ax1.set_xlim(-1.05, 2.05)
    ax1.set_ylim(-0.08, 1.08)
    ax1.set_title(
        "Directed Citations: Corpus Papers → Top 10 References",
        fontsize=11,
        fontweight="bold",
    )
    ax1.axis("off")

    # Panel B: Internal corpus directed citations (Paper -> Paper within crawled corpus)
    corpus_nodes = [
        str(n)
        for n, d in cite_graph.nodes(data=True)
        if "corpus" in str(dict(d).get("role", ""))
    ]
    internal_full = cite_graph.subgraph(corpus_nodes).copy()
    connected = [
        str(n)
        for n in internal_full.nodes()
        if int(internal_full.in_degree(n)) + int(internal_full.out_degree(n)) > 0
    ]
    main_comp_nodes: set[str] = set(connected)
    if connected:
        undirected_int = internal_full.subgraph(connected).to_undirected()
        largest_cc = max(nx.connected_components(undirected_int), key=len)
        main_comp_nodes = {str(n) for n in largest_cc}

    comp_ranked = sorted(
        main_comp_nodes,
        key=lambda n: (
            -(int(internal_full.in_degree(n)) * 2 + int(internal_full.out_degree(n))),
            n,
        ),
    )
    sub_b = internal_full.subgraph(comp_ranked[:20]).copy()

    if sub_b.number_of_nodes() >= 2:
        pos_b = nx.spring_layout(
            sub_b, seed=42, k=2.5 / math.sqrt(sub_b.number_of_nodes()), iterations=100
        )
        colors_b = [
            "#f59e0b"
            if "track2" in str(dict(sub_b.nodes[n]).get("track", ""))
            else ("#10b981" if int(sub_b.in_degree(n)) >= 3 else "#0ea5e9")
            for n in sub_b.nodes()
        ]
        sizes_b = [160 + 85 * int(sub_b.in_degree(n)) for n in sub_b.nodes()]
        nx.draw_networkx_edges(
            sub_b,
            pos_b,
            ax=ax2,
            arrows=True,
            arrowstyle="-|>",
            arrowsize=11,
            width=1.0,
            alpha=0.45,
            edge_color="#475569",
            connectionstyle="arc3,rad=0.08",
        )
        nx.draw_networkx_nodes(
            sub_b,
            pos_b,
            ax=ax2,
            node_size=sizes_b,
            node_color=colors_b,
            edgecolors="#0f172a",
            linewidths=0.9,
        )
        labels_b = {
            n: f"{dict(sub_b.nodes[n]).get('paper_id', n)}: "
            + _short_label(str(dict(sub_b.nodes[n]).get("title", "")), "", 18)
            for n in comp_ranked[:12]
            if n in sub_b
        }
        nx.draw_networkx_labels(
            sub_b,
            pos_b,
            labels=labels_b,
            ax=ax2,
            font_size=7.0,
            font_weight="bold",
            bbox={
                "boxstyle": "round,pad=0.14",
                "fc": "white",
                "ec": "none",
                "alpha": 0.80,
            },
        )
        ax2.scatter(
            [],
            [],
            c="#10b981",
            s=90,
            label="Corpus Hub (in_deg >= 3)",
            edgecolors="#0f172a",
        )
        ax2.scatter(
            [], [], c="#0ea5e9", s=90, label="Track 1 S2ST Paper", edgecolors="#0f172a"
        )
        ax2.scatter(
            [],
            [],
            c="#f59e0b",
            s=90,
            label="Track 2 Madurese Paper",
            edgecolors="#0f172a",
        )
        ax2.legend(
            loc="lower center",
            bbox_to_anchor=(0.5, -0.07),
            ncol=3,
            fontsize=8,
            frameon=True,
        )
        ax2.margins(0.18)

    ax2.set_title(
        f"Internal Corpus Directed Subgraph (Top {sub_b.number_of_nodes()} Connected Papers)",
        fontsize=11,
        fontweight="bold",
    )
    ax2.axis("off")

    fig.tight_layout()
    fig.savefig(out_dir / "fig_directed_citation.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def render_coupling_figure(
    coupling_graph: nx.Graph,
    node_rows: list[dict[str, Any]],
    out_dir: Path,
    clusters: list[dict[str, Any]] | None = None,
) -> None:
    """Render bibliographic coupling cluster network PNG for the corpus papers."""
    _draw_cluster_network(
        coupling_graph,
        node_rows,
        out_dir / "fig_coupling_network.png",
        "S2ST & Low-Resource MT Bibliographic Coupling Network (Top 30 Corpus Papers)",
        size_key="out_degree",
        clusters=clusters,
    )


def main() -> None:
    """CLI entrypoint for building citation, co-citation, and coupling graphs."""
    parser = argparse.ArgumentParser(
        description="Compute citation, co-citation, and bibliographic coupling networks."
    )
    parser.add_argument(
        "--corpus",
        default="data/Web-Mining/s2st/slr/papers_corpus.csv",
        help="Path to crawled corpus CSV",
    )
    parser.add_argument(
        "--references",
        default="data/Web-Mining/s2st/citations/references_normalized.csv",
        help="Path to normalized citation edge CSV",
    )
    parser.add_argument(
        "--out-dir",
        default="data/Web-Mining/s2st/graphs",
        help="Output directory for graph exports and plots",
    )
    parser.add_argument("--min-in-degree", type=int, default=2)
    parser.add_argument("--min-cocite", type=int, default=2)
    parser.add_argument("--min-shared-refs", type=int, default=3)
    args = parser.parse_args()

    corpus_path = Path(args.corpus)
    refs_path = Path(args.references)
    if not corpus_path.exists() or not refs_path.exists():
        sys.exit("Missing corpus or normalized references CSV.")

    corpus_rows = read_csv_rows(corpus_path)
    edge_rows = read_csv_rows(refs_path)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cite_graph, _ = build_citation_graph(corpus_rows, edge_rows)
    pagerank_scores = (
        nx.pagerank(cite_graph) if cite_graph.number_of_edges() > 0 else {}
    )

    top_cited: list[dict[str, Any]] = []
    for nid, data in cite_graph.nodes(data=True):
        in_deg = int(cite_graph.in_degree(nid))
        if in_deg <= 0:
            continue
        title_str = str(data.get("title", ""))
        top_cited.append(
            {
                "node_id": nid,
                "title": title_str,
                "year": data.get("year", ""),
                "venue": data.get("venue", ""),
                "doi": data.get("doi", ""),
                "role": data.get("role", ""),
                "work_category": classify_work_category(title_str),
                "in_degree": in_deg,
                "out_degree": int(cite_graph.out_degree(nid)),
                "pagerank": round(float(pagerank_scores.get(nid, 0.0)), 6),
            }
        )
    top_cited.sort(key=lambda r: (-int(r["in_degree"]), -float(r["pagerank"])))

    cocite = compute_cocitation_analysis(
        cite_graph,
        min_in_degree=args.min_in_degree,
        min_cocite=args.min_cocite,
    )
    coupling = compute_bibliographic_coupling(
        cite_graph,
        min_shared_refs=args.min_shared_refs,
    )
    sensitivity = run_sensitivity_sweep(cite_graph)
    desc_stats = summarize_descriptive_stats(corpus_rows, edge_rows)

    cluster_theme_rows = [
        {"graph_type": "cocitation", **row} for row in cocite["clusters"]
    ] + [
        {"graph_type": "bibliographic_coupling", **row} for row in coupling["clusters"]
    ]

    write_csv_rows(
        out_dir / "top_cited_papers.csv",
        top_cited,
        [
            "node_id",
            "title",
            "year",
            "venue",
            "doi",
            "role",
            "work_category",
            "in_degree",
            "out_degree",
            "pagerank",
        ],
    )
    write_csv_rows(
        out_dir / "cocitation_pairs.csv",
        cocite["pairs"],
        [
            "paper_a_id",
            "paper_a_title",
            "paper_a_year",
            "paper_a_venue",
            "paper_a_in_degree",
            "paper_b_id",
            "paper_b_title",
            "paper_b_year",
            "paper_b_venue",
            "paper_b_in_degree",
            "cocitation_count",
            "salton_cosine",
            "jaccard_similarity",
            "shared_citing_papers",
        ],
    )
    write_csv_rows(
        out_dir / "cocitation_nodes.csv",
        cocite["nodes"],
        [
            "node_id",
            "title",
            "year",
            "venue",
            "doi",
            "role",
            "work_category",
            "in_degree",
            "cocitation_degree",
            "weighted_cocitation",
            "degree_centrality",
            "betweenness_centrality",
            "community_id",
        ],
    )
    write_csv_rows(
        out_dir / "cocitation_venues.csv",
        cocite["venue_pairs"],
        ["venue_a", "venue_b", "cocitation_weight"],
    )
    write_csv_rows(
        out_dir / "coupling_pairs.csv",
        coupling["pairs"],
        [
            "paper_a_id",
            "paper_a_node",
            "paper_a_title",
            "paper_a_year",
            "paper_a_out_degree",
            "paper_b_id",
            "paper_b_node",
            "paper_b_title",
            "paper_b_year",
            "paper_b_out_degree",
            "shared_refs_count",
            "salton_cosine",
            "jaccard_similarity",
            "shared_ref_ids",
        ],
    )
    write_csv_rows(
        out_dir / "coupling_nodes.csv",
        coupling["nodes"],
        [
            "node_id",
            "paper_id",
            "title",
            "year",
            "venue",
            "track",
            "work_category",
            "out_degree",
            "coupling_degree",
            "weighted_coupling",
            "degree_centrality",
            "betweenness_centrality",
            "community_id",
        ],
    )
    write_csv_rows(
        out_dir / "cluster_themes.csv",
        cluster_theme_rows,
        [
            "graph_type",
            "community_id",
            "theme_name",
            "node_count",
            "lead_paper",
            "lead_year",
            "top_members",
        ],
    )
    write_csv_rows(
        out_dir / "sensitivity_analysis.csv",
        sensitivity,
        [
            "min_citations_k",
            "min_cocite_w",
            "nodes",
            "edges",
            "density",
            "communities",
            "modularity",
            "top_pair_weight",
        ],
    )

    render_cocitation_figures(
        cocite["cocite_graph"],
        cocite["nodes"],
        cocite["pairs"],
        out_dir,
        cocite["clusters"],
    )
    render_coupling_figure(
        coupling["coupling_graph"],
        coupling["nodes"],
        out_dir,
        coupling["clusters"],
    )
    render_directed_citation_figures(cite_graph, top_cited, out_dir)

    work_cat_counts = Counter(str(r["work_category"]) for r in top_cited)
    summary = {
        "directed_citation_graph": {
            "nodes": cite_graph.number_of_nodes(),
            "edges": cite_graph.number_of_edges(),
            "density": round(float(nx.density(cite_graph)), 6),
            "corpus_nodes": sum(
                1
                for _, d in cite_graph.nodes(data=True)
                if "corpus" in str(d.get("role", ""))
            ),
            "cited_nodes_total": len(top_cited),
            "work_category_counts": dict(work_cat_counts),
            "internal_corpus_edges": sum(
                1
                for u, v in cite_graph.edges()
                if "corpus" in str(cite_graph.nodes[u].get("role", ""))
                and "corpus" in str(cite_graph.nodes[v].get("role", ""))
            ),
        },
        "cocitation_graph": {
            "matrix_shape": cocite["matrix_shape"],
            "effective_min_cocite": cocite["effective_min_cocite"],
            "nodes": cocite["cocite_graph"].number_of_nodes(),
            "edges": cocite["cocite_graph"].number_of_edges(),
            "communities": len({r["community_id"] for r in cocite["nodes"]}),
            "modularity": cocite["modularity"],
            "clusters": cocite["clusters"],
            "top_pairs": cocite["pairs"][:15],
        },
        "bibliographic_coupling": {
            "effective_min_shared": coupling["effective_min_shared"],
            "nodes": coupling["coupling_graph"].number_of_nodes(),
            "edges": coupling["coupling_graph"].number_of_edges(),
            "communities": len({r["community_id"] for r in coupling["nodes"]}),
            "modularity": coupling["modularity"],
            "clusters": coupling["clusters"],
            "top_pairs": coupling["pairs"][:15],
        },
        "sensitivity_analysis": sensitivity,
        "descriptive_stats": desc_stats,
    }
    (out_dir / "citation_network.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        f"Citation Graph: V={cite_graph.number_of_nodes()}, E={cite_graph.number_of_edges()} | "
        f"Co-Citation: V={cocite['cocite_graph'].number_of_nodes()}, "
        f"E={cocite['cocite_graph'].number_of_edges()}, Q={cocite['modularity']} | "
        f"Coupling: V={coupling['coupling_graph'].number_of_nodes()}, "
        f"E={coupling['coupling_graph'].number_of_edges()}, Q={coupling['modularity']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
