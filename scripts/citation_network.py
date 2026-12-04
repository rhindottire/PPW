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


def compute_cocitation_analysis(
    graph: nx.DiGraph,
    *,
    min_in_degree: int = 2,
    min_cocite: int = 2,
) -> dict[str, Any]:
    """Compute sparse co-citation matrix C = A^T A, metrics, and community clusters."""
    citing_nodes = sorted(str(n) for n, d in graph.out_degree() if d > 0)
    cited_nodes = sorted(str(n) for n, d in graph.in_degree() if d >= min_in_degree)

    if len(cited_nodes) < 2:
        cited_nodes = sorted(str(n) for n, d in graph.in_degree() if d >= 1)

    citing_idx = {n: i for i, n in enumerate(citing_nodes)}
    cited_idx = {n: j for j, n in enumerate(cited_nodes)}

    rows_i: list[int] = []
    cols_j: list[int] = []
    citers_by_target: dict[str, set[str]] = {n: set() for n in cited_nodes}

    for u, v in graph.edges():
        su, sv = str(u), str(v)
        if su in citing_idx and sv in cited_idx:
            rows_i.append(citing_idx[su])
            cols_j.append(cited_idx[sv])
            pid = str(graph.nodes[su].get("paper_id") or su)
            citers_by_target[sv].add(pid)

    n_citing = len(citing_nodes)
    n_cited = len(cited_nodes)
    if n_citing == 0 or n_cited < 2:
        return {
            "cocite_graph": nx.Graph(),
            "pairs": [],
            "nodes": [],
            "venue_pairs": [],
            "effective_min_cocite": min_cocite,
            "matrix_shape": [n_citing, n_cited],
        }

    adj = sparse.csr_matrix(
        (np.ones(len(rows_i), dtype=np.int32), (rows_i, cols_j)),
        shape=(n_citing, n_cited),
    )
    cocite_mat = (adj.T @ adj).tocoo()

    raw_pairs: list[tuple[str, str, int]] = []
    for i, j, val in zip(cocite_mat.row, cocite_mat.col, cocite_mat.data, strict=True):
        if int(i) < int(j) and int(val) > 0:
            raw_pairs.append((cited_nodes[int(i)], cited_nodes[int(j)], int(val)))

    effective_min = min_cocite
    filtered_pairs = [p for p in raw_pairs if p[2] >= effective_min]
    if len(filtered_pairs) < 5 and effective_min > 1:
        effective_min = 1
        filtered_pairs = raw_pairs

    cocite_graph = nx.Graph()
    pair_rows: list[dict[str, Any]] = []
    venue_pair_counter: Counter[tuple[str, str]] = Counter()

    for node_a, node_b, weight in sorted(
        filtered_pairs, key=lambda x: (-x[2], x[0], x[1])
    ):
        deg_a = len(citers_by_target[node_a])
        deg_b = len(citers_by_target[node_b])
        salton = weight / math.sqrt(deg_a * deg_b) if deg_a and deg_b else 0.0
        union_sz = deg_a + deg_b - weight
        jaccard = weight / union_sz if union_sz > 0 else 0.0
        shared = sorted(citers_by_target[node_a] & citers_by_target[node_b])

        meta_a = graph.nodes[node_a]
        meta_b = graph.nodes[node_b]

        for nid, meta, deg in ((node_a, meta_a, deg_a), (node_b, meta_b, deg_b)):
            if nid not in cocite_graph:
                cocite_graph.add_node(
                    nid,
                    title=meta.get("title", ""),
                    year=meta.get("year", ""),
                    venue=meta.get("venue", ""),
                    doi=meta.get("doi", ""),
                    role=meta.get("role", "reference"),
                    in_degree=deg,
                )
        cocite_graph.add_edge(
            node_a,
            node_b,
            weight=weight,
            salton_cosine=round(salton, 4),
            jaccard=round(jaccard, 4),
        )

        va = str(meta_a.get("venue") or "").strip()
        vb = str(meta_b.get("venue") or "").strip()
        if va and vb:
            v1, v2 = sorted([va, vb])
            venue_pair_counter[(v1, v2)] += weight

        pair_rows.append(
            {
                "paper_a_id": node_a,
                "paper_a_title": meta_a.get("title", ""),
                "paper_a_year": meta_a.get("year", ""),
                "paper_a_venue": va,
                "paper_a_in_degree": deg_a,
                "paper_b_id": node_b,
                "paper_b_title": meta_b.get("title", ""),
                "paper_b_year": meta_b.get("year", ""),
                "paper_b_venue": vb,
                "paper_b_in_degree": deg_b,
                "cocitation_count": weight,
                "salton_cosine": round(salton, 4),
                "jaccard_similarity": round(jaccard, 4),
                "shared_citing_papers": ";".join(shared),
            }
        )

    node_rows: list[dict[str, Any]] = []
    if cocite_graph.number_of_nodes() > 0:
        deg_cent = {
            str(k): float(v) for k, v in nx.degree_centrality(cocite_graph).items()
        }
        btw_cent = {
            str(k): float(v)
            for k, v in nx.betweenness_centrality(cocite_graph, weight=None).items()
        }
        communities = list(
            nx.community.greedy_modularity_communities(cocite_graph, weight="weight")
        )
        comm_map: dict[str, int] = {}
        for cid, comm in enumerate(communities, start=1):
            for node in comm:
                comm_map[str(node)] = cid

        for raw_nid in cocite_graph.nodes():
            nid = str(raw_nid)
            data = dict(cocite_graph.nodes[raw_nid])
            w_deg = sum(
                int(edge_d.get("weight", 1))
                for _, _, edge_d in cocite_graph.edges(raw_nid, data=True)
            )
            node_rows.append(
                {
                    "node_id": nid,
                    "title": str(data.get("title", "")),
                    "year": str(data.get("year", "")),
                    "venue": str(data.get("venue", "")),
                    "doi": str(data.get("doi", "")),
                    "role": str(data.get("role", "")),
                    "in_degree": int(data.get("in_degree", 0)),
                    "cocitation_degree": int(cocite_graph.degree(raw_nid)),
                    "weighted_cocitation": w_deg,
                    "degree_centrality": round(deg_cent.get(nid, 0.0), 4),
                    "betweenness_centrality": round(btw_cent.get(nid, 0.0), 4),
                    "community_id": comm_map.get(nid, 0),
                }
            )
        node_rows.sort(
            key=lambda r: (-int(r["weighted_cocitation"]), -int(r["in_degree"]))
        )

    venue_rows = [
        {"venue_a": va, "venue_b": vb, "cocitation_weight": cnt}
        for (va, vb), cnt in venue_pair_counter.most_common(50)
    ]

    return {
        "cocite_graph": cocite_graph,
        "pairs": pair_rows,
        "nodes": node_rows,
        "venue_pairs": venue_rows,
        "effective_min_cocite": effective_min,
        "matrix_shape": [n_citing, n_cited],
    }


def render_cocitation_figures(
    cocite_graph: nx.Graph,
    node_rows: list[dict[str, Any]],
    pair_rows: list[dict[str, Any]],
    out_dir: Path,
) -> None:
    """Render publication-quality co-citation cluster and heatmap PNG figures."""
    if cocite_graph.number_of_nodes() == 0 or not node_rows:
        return

    top_ids = [r["node_id"] for r in node_rows[:30]]
    sub = cocite_graph.subgraph(top_ids).copy()
    if sub.number_of_nodes() >= 2:
        fig, ax = plt.subplots(figsize=(13, 8.5), dpi=160)
        pos = nx.spring_layout(
            sub,
            seed=42,
            weight="weight",
            k=1.9 / math.sqrt(sub.number_of_nodes()),
            iterations=80,
        )

        comm_by_id = {r["node_id"]: int(r["community_id"]) for r in node_rows}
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
        node_sizes = [
            160 + 65 * int(sub.nodes[n].get("in_degree", 1)) for n in sub.nodes()
        ]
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
            ax.scatter(
                [],
                [],
                c=palette[(cid - 1) % len(palette)],
                s=110,
                label=f"Cluster {cid}",
                edgecolors="#0f172a",
            )
        ax.legend(loc="upper left", frameon=True, fontsize=9, title="Communities")
        ax.margins(0.18)
        ax.set_title(
            "S2ST & Low-Resource MT Co-Citation Cluster Network (Top 30 Nodes)",
            fontsize=13,
            fontweight="bold",
        )
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out_dir / "fig_cocitation_network.png", dpi=160)
        plt.close(fig)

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


def main() -> None:
    """CLI entrypoint for building citation & co-citation graphs."""
    parser = argparse.ArgumentParser(
        description="Compute citation and co-citation networks."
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
        top_cited.append(
            {
                "node_id": nid,
                "title": data.get("title", ""),
                "year": data.get("year", ""),
                "venue": data.get("venue", ""),
                "doi": data.get("doi", ""),
                "role": data.get("role", ""),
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

    render_cocitation_figures(
        cocite["cocite_graph"], cocite["nodes"], cocite["pairs"], out_dir
    )
    render_directed_citation_figures(cite_graph, top_cited, out_dir)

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
            "top_pairs": cocite["pairs"][:15],
        },
    }
    (out_dir / "citation_network.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(
        f"Citation Graph: V={cite_graph.number_of_nodes()}, E={cite_graph.number_of_edges()} | "
        f"Co-Citation: V={cocite['cocite_graph'].number_of_nodes()}, "
        f"E={cocite['cocite_graph'].number_of_edges()}, "
        f"communities={summary['cocitation_graph']['communities']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
