"""FastAPI workbench serving Note 8 S2ST/MT citation, co-citation, and coupling graphs."""

from __future__ import annotations

import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Annotated, Any, Literal

import networkx as nx
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from scripts.citation_network import (
    build_citation_graph,
    classify_work_category,
    compute_bibliographic_coupling,
    compute_cocitation_analysis,
    run_sensitivity_sweep,
    summarize_descriptive_stats,
)
from scripts.extract_references import (
    extract_pdf_text,
    isolate_references_section,
    match_pdf_ref_to_canonical,
    split_reference_entries,
)
from scripts.slr_common import normalize_doi, read_csv_rows

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_S2ST_DIR = Path(
    os.environ.get("PPW_S2ST_DIR", str(ROOT_DIR / "data" / "Web-Mining" / "s2st"))
)
STATIC_DIR = Path(__file__).resolve().parent / "bibliometric_static"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


def _select_stratified_nodes(
    node_rows: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    max_nodes: int,
    *,
    weighted_key: str,
) -> list[dict[str, Any]]:
    """Select balanced representative nodes across core Louvain clusters plus bridges."""
    if len(node_rows) <= max_nodes:
        return node_rows

    by_comm: dict[int, list[dict[str, Any]]] = {}
    for row in node_rows:
        by_comm.setdefault(int(row.get("community_id", 1)), []).append(row)

    ordered_cids = [
        int(c["community_id"])
        for c in clusters
        if int(c.get("node_count", 0)) >= 4 or int(c["community_id"]) <= 5
    ][:6]
    if not ordered_cids:
        ordered_cids = sorted(by_comm)[:6]

    chosen: list[dict[str, Any]] = []
    chosen_ids: set[str] = set()

    def _add(row: dict[str, Any]) -> None:
        nid = str(row["node_id"])
        if nid not in chosen_ids and len(chosen) < max_nodes:
            chosen_ids.add(nid)
            chosen.append(row)

    # Guarantee top-betweenness bridge node per cluster first
    for cid in ordered_cids:
        members = by_comm.get(cid, [])
        if not members:
            continue
        _add(members[0])
        bridge = max(
            members,
            key=lambda r: (
                float(r.get("betweenness_centrality", 0.0)),
                int(r.get(weighted_key, 0)),
            ),
        )
        _add(bridge)

    # Round-robin quota across core clusters so minority clusters (e.g. Madurese #5) remain visible
    idx_by_cid = {cid: 0 for cid in ordered_cids}
    progressed = True
    while len(chosen) < max_nodes and progressed:
        progressed = False
        for cid in ordered_cids:
            members = by_comm.get(cid, [])
            while idx_by_cid[cid] < len(members):
                cand = members[idx_by_cid[cid]]
                idx_by_cid[cid] += 1
                if str(cand["node_id"]) not in chosen_ids:
                    _add(cand)
                    progressed = True
                    break

    for row in node_rows:
        if len(chosen) >= max_nodes:
            break
        _add(row)

    chosen.sort(key=lambda r: -int(r.get(weighted_key, 0)))
    return chosen


def _mark_backbone_links(
    nodes_out: list[dict[str, Any]],
    raw_links: list[dict[str, Any]],
    *,
    per_node: int = 3,
) -> list[dict[str, Any]]:
    """Annotate strongest local + inter-cluster bridge edges for crisp VOSviewer rendering."""
    comm_by_id = {n["id"]: int(n["community_id"]) for n in nodes_out}
    inc_by_node: dict[str, list[tuple[int, int]]] = {}
    best_bridge: dict[tuple[int, int], tuple[int, int]] = {}

    for idx, link in enumerate(raw_links):
        u, v, w = link["source"], link["target"], int(link.get("weight", 1))
        inc_by_node.setdefault(u, []).append((w, idx))
        inc_by_node.setdefault(v, []).append((w, idx))
        c1, c2 = comm_by_id.get(u, 0), comm_by_id.get(v, 0)
        if c1 and c2 and c1 != c2:
            pair = (min(c1, c2), max(c1, c2))
            prev = best_bridge.get(pair)
            if prev is None or w > prev[0]:
                best_bridge[pair] = (w, idx)

    keep_indices: set[int] = {idx for _, idx in best_bridge.values()}
    for edges in inc_by_node.values():
        edges.sort(key=lambda item: -item[0])
        for _, idx in edges[:per_node]:
            keep_indices.add(idx)

    return [
        {**link, "backbone": idx in keep_indices} for idx, link in enumerate(raw_links)
    ]


class BibliometricRepository:
    """In-memory data holder and query engine for the citation workbench."""

    def __init__(self, s2st_dir: Path) -> None:
        self.s2st_dir = s2st_dir
        slr_path = s2st_dir / "slr" / "papers_corpus.csv"
        refs_path = s2st_dir / "citations" / "references_normalized.csv"
        summary_path = s2st_dir / "graphs" / "citation_network.json"

        self.corpus_rows: list[dict[str, str]] = (
            read_csv_rows(slr_path) if slr_path.exists() else []
        )
        self.edge_rows: list[dict[str, str]] = (
            read_csv_rows(refs_path) if refs_path.exists() else []
        )
        self.cite_graph, _ = build_citation_graph(self.corpus_rows, self.edge_rows)
        self.pagerank_scores: dict[str, float] = (
            {str(k): float(v) for k, v in nx.pagerank(self.cite_graph).items()}
            if self.cite_graph.number_of_edges() > 0
            else {}
        )
        self.top_cited: list[dict[str, Any]] = self._build_top_cited()
        self.canonical_pool: list[dict[str, str]] = self._build_canonical_pool()

        if summary_path.exists():
            self.summary: dict[str, Any] = json.loads(
                summary_path.read_text(encoding="utf-8")
            )
        else:
            self.summary = self._compute_summary()

        self.corpus_ref_sets: dict[str, set[str]] = {
            str(n): {str(v) for _, v in self.cite_graph.out_edges(n)}
            for n, d in self.cite_graph.nodes(data=True)
            if "corpus" in str(dict(d).get("role", ""))
        }
        self._network_cache: dict[
            tuple[str, int, int, int, int, str], dict[str, Any]
        ] = {}

    def _build_top_cited(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for nid, data in self.cite_graph.nodes(data=True):
            in_deg = int(self.cite_graph.in_degree(nid))
            if in_deg <= 0:
                continue
            title_str = str(data.get("title", ""))
            rows.append(
                {
                    "node_id": str(nid),
                    "paper_id": str(data.get("paper_id", "")),
                    "title": title_str,
                    "year": str(data.get("year", "")),
                    "venue": str(data.get("venue", "")),
                    "doi": str(data.get("doi", "")),
                    "role": str(data.get("role", "")),
                    "work_category": classify_work_category(title_str),
                    "in_degree": in_deg,
                    "out_degree": int(self.cite_graph.out_degree(nid)),
                    "pagerank": round(self.pagerank_scores.get(str(nid), 0.0), 6),
                }
            )
        rows.sort(key=lambda r: (-int(r["in_degree"]), -float(r["pagerank"])))
        return rows

    def _build_canonical_pool(self) -> list[dict[str, str]]:
        pool_map: dict[str, dict[str, str]] = {}
        for row in self.corpus_rows:
            cid = (row.get("openalex_id") or "").strip() or row.get("paper_id", "")
            if cid and cid not in pool_map:
                pool_map[cid] = {
                    "target_id": cid,
                    "target_title": row.get("title", ""),
                    "target_year": row.get("year", ""),
                    "target_doi": normalize_doi(row.get("doi", "")),
                    "target_arxiv_id": row.get("arxiv_id", ""),
                    "target_venue": row.get("journal", ""),
                }
        for edge in self.edge_rows:
            tid = (edge.get("target_id") or "").strip()
            if tid and tid not in pool_map:
                pool_map[tid] = {
                    "target_id": tid,
                    "target_title": edge.get("target_title", ""),
                    "target_year": edge.get("target_year", ""),
                    "target_doi": normalize_doi(edge.get("target_doi", "")),
                    "target_arxiv_id": edge.get("target_arxiv_id", ""),
                    "target_venue": edge.get("target_venue", ""),
                }
        return list(pool_map.values())

    def _compute_summary(self) -> dict[str, Any]:
        cocite = compute_cocitation_analysis(
            self.cite_graph, min_in_degree=2, min_cocite=2
        )
        coupling = compute_bibliographic_coupling(self.cite_graph, min_shared_refs=3)
        sensitivity = run_sensitivity_sweep(self.cite_graph)
        desc_stats = summarize_descriptive_stats(self.corpus_rows, self.edge_rows)
        work_cats = Counter(str(r["work_category"]) for r in self.top_cited)
        return {
            "directed_citation_graph": {
                "nodes": self.cite_graph.number_of_nodes(),
                "edges": self.cite_graph.number_of_edges(),
                "density": round(float(nx.density(self.cite_graph)), 6)
                if self.cite_graph.number_of_nodes() > 1
                else 0.0,
                "corpus_nodes": len(self.corpus_rows),
                "cited_nodes_total": len(self.top_cited),
                "work_category_counts": dict(work_cats),
                "internal_corpus_edges": sum(
                    1
                    for u, v in self.cite_graph.edges()
                    if "corpus" in str(self.cite_graph.nodes[u].get("role", ""))
                    and "corpus" in str(self.cite_graph.nodes[v].get("role", ""))
                ),
            },
            "cocitation_graph": {
                "matrix_shape": cocite["matrix_shape"],
                "effective_min_cocite": cocite["effective_min_cocite"],
                "nodes": cocite["cocite_graph"].number_of_nodes(),
                "edges": cocite["cocite_graph"].number_of_edges(),
                "communities": len(cocite["clusters"]),
                "modularity": cocite["modularity"],
                "clusters": cocite["clusters"],
                "top_pairs": cocite["pairs"][:15],
            },
            "bibliographic_coupling": {
                "effective_min_shared": coupling["effective_min_shared"],
                "nodes": coupling["coupling_graph"].number_of_nodes(),
                "edges": coupling["coupling_graph"].number_of_edges(),
                "communities": len(coupling["clusters"]),
                "modularity": coupling["modularity"],
                "clusters": coupling["clusters"],
                "top_pairs": coupling["pairs"][:15],
            },
            "sensitivity_analysis": sensitivity,
            "descriptive_stats": desc_stats,
        }

    def _build_cocitation_heatmap(self) -> dict[str, Any]:
        """Build 15x15 co-citation matrix payload for interactive heatmap rendering."""
        top_net = self.get_network("cocitation", 2, 2, 3, 15, "top")
        nodes = top_net["nodes"]
        if not nodes:
            return {"labels": [], "nodes": [], "matrix": []}
        idx_map = {n["id"]: i for i, n in enumerate(nodes)}
        sz = len(nodes)
        counts = [[0] * sz for _ in range(sz)]
        for link in top_net["links"]:
            ia = idx_map.get(link["source"])
            ib = idx_map.get(link["target"])
            if ia is not None and ib is not None:
                w = int(link["weight"])
                counts[ia][ib] = w
                counts[ib][ia] = w
        return {
            "nodes": [
                {
                    "id": n["id"],
                    "short_label": (
                        f"{n['title'][:26]}… ({n['year']})"
                        if len(n["title"]) > 28
                        else f"{n['title']} ({n['year']})"
                    ),
                    "title": n["title"],
                    "year": n["year"],
                    "community_id": n["community_id"],
                    "in_degree": n["base_degree"],
                }
                for n in nodes
            ],
            "matrix": counts,
        }

    def get_overview(self) -> dict[str, Any]:
        venues_path = self.s2st_dir / "graphs" / "cocitation_venues.csv"
        venue_rows = read_csv_rows(venues_path)[:15] if venues_path.exists() else []
        queries_path = self.s2st_dir / "slr" / "queries_used.json"
        search_log_path = self.s2st_dir / "slr" / "search_log.csv"
        queries_meta = (
            json.loads(queries_path.read_text(encoding="utf-8"))
            if queries_path.exists()
            else {}
        )
        search_log_rows = (
            read_csv_rows(search_log_path) if search_log_path.exists() else []
        )
        cocite_themes = self.summary.get("cocitation_graph", {}).get("clusters", [])
        coupling_themes = self.summary.get("bibliographic_coupling", {}).get(
            "clusters", []
        )
        return {
            **self.summary,
            "top_cited": self.top_cited[:25],
            "cocitation_venues": venue_rows,
            "cocitation_heatmap": self._build_cocitation_heatmap(),
            "query_context": {
                "year_start": queries_meta.get("year_start", 2019),
                "year_end": queries_meta.get("year_end", 2026),
                "tracks": queries_meta.get("tracks", {}),
                "search_log": search_log_rows,
            },
            "cluster_themes": [{"graph_type": "cocitation", **c} for c in cocite_themes]
            + [{"graph_type": "bibliographic_coupling", **c} for c in coupling_themes],
        }

    def get_network(
        self,
        mode: Literal["cocitation", "coupling", "directed"],
        min_k: int,
        min_w: int,
        min_s: int,
        max_nodes: int,
        sampling: Literal["stratified", "top"] = "stratified",
    ) -> dict[str, Any]:
        """Return interactive nodes, links, clusters, and pair tables for a graph view."""
        cache_key = (mode, min_k, min_w, min_s, max_nodes, sampling)
        cached = self._network_cache.get(cache_key)
        if cached is not None:
            return cached

        if mode == "directed":
            selected_rows = self.top_cited[:max_nodes]
            keep_ids = {r["node_id"] for r in selected_rows}
            nodes_out = [
                {
                    "id": r["node_id"],
                    "title": r["title"],
                    "year": r["year"],
                    "venue": r["venue"],
                    "doi": r["doi"],
                    "role": r["role"],
                    "work_category": r["work_category"],
                    "base_degree": r["in_degree"],
                    "weighted_degree": r["in_degree"],
                    "betweenness": r["pagerank"],
                    "community_id": 1 if "corpus" in r["role"] else 2,
                }
                for r in selected_rows
            ]
            raw_links = [
                {"source": str(u), "target": str(v), "weight": 1}
                for u, v in self.cite_graph.edges()
                if str(u) in keep_ids and str(v) in keep_ids
            ]
            links_out = _mark_backbone_links(nodes_out, raw_links, per_node=3)
            payload = {
                "mode": mode,
                "sampling": sampling,
                "params": {"min_k": min_k, "min_w": min_w, "min_s": min_s},
                "stats": {
                    "nodes": self.cite_graph.number_of_nodes(),
                    "edges": self.cite_graph.number_of_edges(),
                    "rendered_nodes": len(nodes_out),
                    "rendered_edges": len(links_out),
                    "backbone_edges": sum(1 for ln in links_out if ln["backbone"]),
                    "density": self.summary["directed_citation_graph"]["density"],
                    "communities": 2,
                    "modularity": 0.0,
                    "effective_threshold": 1,
                },
                "clusters": [
                    {
                        "community_id": 1,
                        "theme_name": "In-Corpus S2ST & Madurese Papers",
                        "node_count": sum(
                            1 for n in nodes_out if n["community_id"] == 1
                        ),
                    },
                    {
                        "community_id": 2,
                        "theme_name": "External Foundational References",
                        "node_count": sum(
                            1 for n in nodes_out if n["community_id"] == 2
                        ),
                    },
                ],
                "nodes": nodes_out,
                "links": links_out,
                "top_pairs": [],
            }
            self._network_cache[cache_key] = payload
            return payload

        if mode == "coupling":
            res = compute_bibliographic_coupling(self.cite_graph, min_shared_refs=min_s)
            proj_graph = res["coupling_graph"]
            node_rows = res["nodes"]
            pair_rows = res["pairs"]
            weight_key = "shared_refs_count"
            base_key = "out_degree"
            weighted_key = "weighted_coupling"
            effective = res["effective_min_shared"]
        else:
            res = compute_cocitation_analysis(
                self.cite_graph, min_in_degree=min_k, min_cocite=min_w
            )
            proj_graph = res["cocite_graph"]
            node_rows = res["nodes"]
            pair_rows = res["pairs"]
            weight_key = "cocitation_count"
            base_key = "in_degree"
            weighted_key = "weighted_cocitation"
            effective = res["effective_min_cocite"]

        rendered = (
            _select_stratified_nodes(
                node_rows, res["clusters"], max_nodes, weighted_key=weighted_key
            )
            if sampling == "stratified"
            else node_rows[:max_nodes]
        )
        keep_ids = {str(r["node_id"]) for r in rendered}
        nodes_out = [
            {
                "id": str(r["node_id"]),
                "title": r["title"],
                "year": r["year"],
                "venue": r["venue"],
                "doi": r.get("doi", ""),
                "role": r.get("role", "corpus"),
                "work_category": r.get("work_category", "topical_domain"),
                "base_degree": int(r.get(base_key, 0)),
                "weighted_degree": int(r.get(weighted_key, 0)),
                "betweenness": float(r.get("betweenness_centrality", 0.0)),
                "community_id": int(r.get("community_id", 1)),
            }
            for r in rendered
        ]
        raw_links = [
            {
                "source": str(u),
                "target": str(v),
                "weight": int(d.get("weight", 1)),
            }
            for u, v, d in proj_graph.edges(data=True)
            if str(u) in keep_ids and str(v) in keep_ids
        ]
        links_out = _mark_backbone_links(nodes_out, raw_links, per_node=3)
        density = (
            round(float(nx.density(proj_graph)), 4)
            if proj_graph.number_of_nodes() > 1
            else 0.0
        )
        top_pairs_out = [
            {
                "paper_a_title": p["paper_a_title"],
                "paper_a_year": p["paper_a_year"],
                "paper_b_title": p["paper_b_title"],
                "paper_b_year": p["paper_b_year"],
                "weight": p[weight_key],
                "salton_cosine": p["salton_cosine"],
                "jaccard_similarity": p["jaccard_similarity"],
            }
            for p in pair_rows[:25]
        ]
        payload = {
            "mode": mode,
            "sampling": sampling,
            "params": {"min_k": min_k, "min_w": min_w, "min_s": min_s},
            "stats": {
                "nodes": proj_graph.number_of_nodes(),
                "edges": proj_graph.number_of_edges(),
                "rendered_nodes": len(nodes_out),
                "rendered_edges": len(links_out),
                "backbone_edges": sum(1 for ln in links_out if ln["backbone"]),
                "density": density,
                "communities": len(res["clusters"]),
                "modularity": res["modularity"],
                "effective_threshold": effective,
            },
            "clusters": res["clusters"],
            "nodes": nodes_out,
            "links": links_out,
            "top_pairs": top_pairs_out,
        }
        self._network_cache[cache_key] = payload
        return payload

    def analyze_uploaded_pdf(self, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        """Extract references from an uploaded PDF and match against known citation graph."""
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413, detail="PDF exceeds 25 MB upload limit."
            )

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(raw_bytes)
            tmp_path = Path(tmp.name)

        try:
            full_text = extract_pdf_text(tmp_path, max_pages=100)
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail=f"Unable to parse PDF file: {exc}"
            ) from exc
        finally:
            tmp_path.unlink(missing_ok=True)

        ref_block = isolate_references_section(full_text)
        used_fallback = False
        if not ref_block:
            ref_block = full_text
            used_fallback = True
        parsed_refs = split_reference_entries(ref_block)

        extracted: list[dict[str, Any]] = []
        matched_target_ids: set[str] = set()
        for idx, ref in enumerate(parsed_refs, start=1):
            match = match_pdf_ref_to_canonical(ref, self.canonical_pool)
            tid = match["target_id"] if match else ""
            if tid:
                matched_target_ids.add(tid)
            in_deg = (
                int(self.cite_graph.in_degree(tid))
                if tid and tid in self.cite_graph
                else 0
            )
            extracted.append(
                {
                    "index": idx,
                    "title_guess": ref.get("title_guess")
                    or ref.get("raw_reference", "")[:140],
                    "year": ref.get("year", ""),
                    "doi": ref.get("doi", ""),
                    "arxiv_id": ref.get("arxiv_id", ""),
                    "matched_target_id": tid,
                    "matched_title": match["target_title"] if match else "",
                    "matched_in_degree": in_deg,
                    "match_status": "matched_known" if match else "unmatched_external",
                }
            )

        related_corpus: list[dict[str, Any]] = []
        for nid, ref_set in self.corpus_ref_sets.items():
            shared = matched_target_ids & ref_set
            if not shared:
                continue
            node_data = dict(self.cite_graph.nodes[nid])
            related_corpus.append(
                {
                    "node_id": nid,
                    "paper_id": str(node_data.get("paper_id", "")),
                    "title": str(node_data.get("title", "")),
                    "year": str(node_data.get("year", "")),
                    "venue": str(node_data.get("venue", "")),
                    "shared_refs_count": len(shared),
                    "corpus_out_degree": len(ref_set),
                }
            )
        related_corpus.sort(
            key=lambda r: (-int(r["shared_refs_count"]), str(r["paper_id"]))
        )

        return {
            "filename": filename,
            "used_fulltext_fallback": used_fallback,
            "extracted_count": len(extracted),
            "matched_known_count": sum(
                1 for r in extracted if r["match_status"] == "matched_known"
            ),
            "unique_matched_targets": len(matched_target_ids),
            "extracted_references": extracted[:100],
            "closest_corpus_papers": related_corpus[:10],
        }


def create_app(s2st_dir: Path | None = None) -> FastAPI:
    """Instantiate FastAPI application backed by the citation repository."""
    repo = BibliometricRepository(s2st_dir or DEFAULT_S2ST_DIR)
    application = FastAPI(
        title="S2ST & Low-Resource MT Bibliometric Workbench",
        version="1.0.0",
    )

    @application.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "corpus_papers": len(repo.corpus_rows),
            "citation_edges": len(repo.edge_rows),
            "cocitation_nodes": repo.summary["cocitation_graph"]["nodes"],
            "coupling_nodes": repo.summary["bibliographic_coupling"]["nodes"],
        }

    @application.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @application.get("/api/overview")
    def overview() -> dict[str, Any]:
        return repo.get_overview()

    @application.get("/api/network")
    def network(
        mode: Literal["cocitation", "coupling", "directed"] = "cocitation",
        min_k: int = Query(default=2, ge=1, le=20),
        min_w: int = Query(default=2, ge=1, le=20),
        min_s: int = Query(default=3, ge=1, le=25),
        max_nodes: int = Query(default=36, ge=10, le=200),
        sampling: Literal["stratified", "top"] = "stratified",
    ) -> dict[str, Any]:
        return repo.get_network(mode, min_k, min_w, min_s, max_nodes, sampling)

    @application.post("/api/upload-pdf")
    async def upload_pdf(file: Annotated[UploadFile, File()]) -> dict[str, Any]:
        fname = (file.filename or "uploaded.pdf").strip()
        if not fname.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400, detail="Only .pdf files are supported."
            )
        raw_bytes = await file.read()
        return repo.analyze_uploaded_pdf(fname, raw_bytes)

    return application


app = create_app()
