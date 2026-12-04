"""Offline unit tests for S2ST crawling, reference extraction, and co-citation graph."""

from __future__ import annotations

from pathlib import Path

from scripts.citation_network import (
    build_citation_graph,
    classify_work_category,
    compute_bibliographic_coupling,
    compute_cocitation_analysis,
    render_directed_citation_figures,
    run_sensitivity_sweep,
    summarize_cluster_theme,
    summarize_descriptive_stats,
)
from scripts.crawl_s2st_literature import deduplicate_records
from scripts.extract_references import (
    _parse_reference_fields,
    isolate_references_section,
    reconcile_references,
    split_reference_entries,
)
from scripts.s2st_query import YEAR_END, YEAR_START, build_query_manifest
from scripts.slr_common import extract_arxiv_id, normalize_doi, normalize_title


def test_query_manifest_and_identifiers() -> None:
    manifest = build_query_manifest()
    assert YEAR_START == 2019
    assert YEAR_END == 2026
    tracks = manifest["tracks"]
    assert isinstance(tracks, dict)
    assert "track1_s2st_low_resource" in tracks
    assert "track2_madurese_mt_speech" in tracks

    assert normalize_doi("https://doi.org/10.18653/V1/2022.ACL-LONG.10.") == (
        "10.18653/v1/2022.acl-long.10"
    )
    assert extract_arxiv_id("https://arxiv.org/abs/2107.05604v2") == "2107.05604"
    assert extract_arxiv_id("10.48550/arXiv.2308.11596") == "2308.11596"
    assert normalize_title("Attention Is All You Need!") == "attention is all you need"


def test_deduplicate_merges_preprint_and_conference_year_gap() -> None:
    records = [
        {
            "paper_id": "",
            "track": "track1_s2st_low_resource",
            "source": "OpenAlex",
            "title": "Direct Speech-to-Speech Translation With Discrete Units",
            "abstract": "ACL version abstract.",
            "authors": "Ann Lee; Peng-Jen Chen",
            "year": "2022",
            "journal": "ACL",
            "doi": "10.18653/v1/2022.acl-long.245",
            "arxiv_id": "",
            "openalex_id": "W422112233",
            "pdf_url": "",
            "cited_by_count": "120",
            "referenced_works_count": "45",
            "doc_type": "article",
            "keywords": "S2ST",
        },
        {
            "paper_id": "",
            "track": "track1_s2st_low_resource",
            "source": "arXiv",
            "title": "Direct speech-to-speech translation with discrete units",
            "abstract": "arXiv abstract",
            "authors": "Ann Lee",
            "year": "2021",
            "journal": "arXiv",
            "doi": "10.48550/arxiv.2107.05604",
            "arxiv_id": "2107.05604",
            "openalex_id": "",
            "pdf_url": "https://arxiv.org/pdf/2107.05604.pdf",
            "cited_by_count": "0",
            "referenced_works_count": "0",
            "doc_type": "preprint",
            "keywords": "cs.CL",
        },
    ]

    merged, dup_count = deduplicate_records(records)
    assert dup_count == 1
    assert len(merged) == 1
    assert merged[0]["paper_id"] == "P001"
    assert merged[0]["source"] == "OpenAlex; arXiv"
    assert merged[0]["pdf_url"] == "https://arxiv.org/pdf/2107.05604.pdf"
    assert merged[0]["openalex_id"] == "W422112233"


def test_pdf_reference_extraction_and_reconciliation() -> None:
    synthetic_text = (
        "1. Introduction\n"
        "We discuss speech translation.\n"
        "See our earlier discussion before moving on.\n"
        + ("Filler prose about acoustic modeling. " * 35)
        + "\nReferences\n"
        "[1] A. Vaswani, N. Shazeer, et al. Attention Is All You Need. "
        "NeurIPS 2017. arXiv:1706.03762.\n"
        "[2] Y. Jia et al. Direct speech-to-speech translation with a sequence-to-sequence "
        "model. Interspeech 2019. doi:10.21437/Interspeech.2019-1951.\n"
        "[3] M. Researcher. Madurese Corpus Builder for Low-Resource Translation. "
        "Local Workshop 2024.\n"
        "[4] S. Author. Acoustic Discrete Units for Unwritten Speech Processing. "
        "IEEE SLT 2022.\n"
        "\nAppendix A\nHyperparameters table.\n"
    )
    ref_block = isolate_references_section(synthetic_text)
    assert "Vaswani" in ref_block
    assert "Hyperparameters table" not in ref_block

    parsed = split_reference_entries(ref_block)
    assert len(parsed) == 4
    assert parsed[0]["arxiv_id"] == "1706.03762"
    assert parsed[1]["doi"] == "10.21437/interspeech.2019-1951"

    corpus = [
        {
            "paper_id": "P001",
            "openalex_id": "W1001",
            "title": "Paper One",
            "year": "2024",
        },
        {
            "paper_id": "P002",
            "openalex_id": "W1002",
            "title": "Paper Two",
            "year": "2025",
        },
    ]
    oa_refs = {"W1001": ["W_VASWANI", "W_JIA"], "W1002": ["W_VASWANI", "W_JIA"]}
    oa_meta = {
        "W_VASWANI": {
            "target_id": "W_VASWANI",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "target_venue": "NeurIPS",
            "target_first_author": "Ashish Vaswani",
        },
        "W_JIA": {
            "target_id": "W_JIA",
            "target_title": "Direct speech-to-speech translation with a sequence-to-sequence model",
            "target_year": "2019",
            "target_doi": "10.21437/interspeech.2019-1951",
            "target_arxiv_id": "",
            "target_venue": "Interspeech",
            "target_first_author": "Ye Jia",
        },
    }
    pdf_by_paper = {
        "P001": parsed[:3],
        "P002": [
            {
                "raw_reference": "Madurese Corpus Builder for Low-Resource Translation (2024)",
                "doi": "",
                "arxiv_id": "",
                "year": "2024",
                "title_guess": "Madurese Corpus Builder for Low-Resource Translation",
            }
        ],
    }

    edges = reconcile_references(corpus, pdf_by_paper, oa_refs, oa_meta)
    p1_edges = {
        e["target_id"]: e["extraction_method"]
        for e in edges
        if e["source_paper_id"] == "P001"
    }
    assert p1_edges["W_VASWANI"] == "pdf+openalex"
    assert p1_edges["W_JIA"] == "pdf+openalex"

    # Unmatched local Madurese reference in P001 and P002 must merge to one PDFREF node
    pdf_only_ids = [
        e["target_id"] for e in edges if e["target_id"].startswith("PDFREF_")
    ]
    assert len(pdf_only_ids) == 2
    assert pdf_only_ids[0] == pdf_only_ids[1]


def test_citation_graph_and_cocitation_matrix() -> None:
    corpus = [
        {
            "paper_id": "P001",
            "openalex_id": "W1",
            "title": "S2ST One",
            "year": "2023",
            "journal": "ACL",
            "authors": "Alice Researcher; Bob Author",
        },
        {
            "paper_id": "P002",
            "openalex_id": "W2",
            "title": "S2ST Two",
            "year": "2024",
            "journal": "EMNLP",
        },
        {
            "paper_id": "P003",
            "openalex_id": "W3",
            "title": "S2ST Three",
            "year": "2025",
            "journal": "ICASSP",
        },
    ]
    edges = [
        {
            "source_paper_id": "P001",
            "source_openalex_id": "W1",
            "target_id": "R_TRANS",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_venue": "NeurIPS",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "extraction_method": "pdf+openalex",
        },
        {
            "source_paper_id": "P001",
            "source_openalex_id": "W1",
            "target_id": "R_TRANSL",
            "target_title": "Translatotron",
            "target_year": "2019",
            "target_venue": "Interspeech",
            "target_doi": "10.21437/interspeech.2019-1951",
            "target_arxiv_id": "",
            "extraction_method": "pdf+openalex",
        },
        {
            "source_paper_id": "P002",
            "source_openalex_id": "W2",
            "target_id": "R_TRANS",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_venue": "NeurIPS",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P002",
            "source_openalex_id": "W2",
            "target_id": "R_TRANSL",
            "target_title": "Translatotron",
            "target_year": "2019",
            "target_venue": "Interspeech",
            "target_doi": "10.21437/interspeech.2019-1951",
            "target_arxiv_id": "",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P003",
            "source_openalex_id": "W3",
            "target_id": "R_TRANSL",
            "target_title": "Translatotron",
            "target_year": "2019",
            "target_venue": "Interspeech",
            "target_doi": "10.21437/interspeech.2019-1951",
            "target_arxiv_id": "",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P003",
            "source_openalex_id": "W3",
            "target_id": "W1",
            "target_title": "S2ST One",
            "target_year": "2023",
            "target_venue": "ACL",
            "target_doi": "",
            "target_arxiv_id": "",
            "extraction_method": "openalex",
        },
    ]

    graph, _ = build_citation_graph(corpus, edges)
    assert graph.number_of_nodes() == 5
    assert graph.number_of_edges() == 6
    assert graph.nodes["W1"]["role"] == "corpus+reference"

    cocite = compute_cocitation_analysis(graph, min_in_degree=2, min_cocite=2)
    pairs = cocite["pairs"]
    assert len(pairs) == 1
    pair = pairs[0]
    assert {pair["paper_a_id"], pair["paper_b_id"]} == {"R_TRANS", "R_TRANSL"}
    assert pair["cocitation_count"] == 2
    assert pair["shared_citing_papers"] == "P001;P002"
    assert cocite["venue_pairs"][0]["cocitation_weight"] == 2


def test_parse_reference_preserves_year_and_merges_corpus_citations(
    tmp_path: Path,
) -> None:
    parsed = _parse_reference_fields(
        "[1] A. Author. 2021. RDrop: Regularized dropout for neural networks. NeurIPS 2021."
    )
    assert parsed["year"] == "2021"
    assert parsed["title_guess"].startswith("RDrop:")

    corpus = [
        {
            "paper_id": "P001",
            "openalex_id": "W1",
            "title": "Paper One",
            "year": "2024",
            "journal": "ACL",
        },
        {
            "paper_id": "P089",
            "openalex_id": "W89",
            "title": "Revisiting End-to-End Speech-to-Text Translation From Scratch",
            "year": "2022",
            "journal": "arXiv",
        },
    ]
    pdf_by_paper = {
        "P001": [
            {
                "raw_reference": "M. Sperber. 2022. Revisiting End-to-End Speech-to-Text Translation From Scratch.",
                "doi": "",
                "arxiv_id": "",
                "year": "2022",
                "title_guess": "Revisiting End-to-End Speech-to-Text Translation From Scratch",
            }
        ]
    }
    edges = reconcile_references(corpus, pdf_by_paper, {}, {})
    assert len(edges) == 1
    assert edges[0]["target_id"] == "W89"
    assert edges[0]["extraction_method"] == "pdf+openalex"

    graph, _ = build_citation_graph(corpus, edges)
    top_cited = [
        {
            "node_id": "W89",
            "title": "Revisiting End-to-End Speech-to-Text Translation From Scratch",
            "year": "2022",
            "in_degree": 1,
        }
    ]
    render_directed_citation_figures(graph, top_cited, tmp_path)
    out_png = tmp_path / "fig_directed_citation.png"
    assert out_png.exists() and out_png.stat().st_size > 10_000


def test_bibliographic_coupling_sensitivity_and_taxonomy() -> None:
    corpus = [
        {
            "paper_id": "P001",
            "openalex_id": "W1",
            "title": "Direct Speech-to-Speech Translation with Discrete Units",
            "year": "2023",
            "journal": "ACL",
            "authors": "Alice Researcher; Bob Author",
        },
        {
            "paper_id": "P002",
            "openalex_id": "W2",
            "title": "Translatotron Model for Unwritten Speech",
            "year": "2024",
            "journal": "Interspeech",
        },
        {
            "paper_id": "P003",
            "openalex_id": "W3",
            "title": "Back Translation for Speech-to-text Translation",
            "year": "2025",
            "journal": "EMNLP",
        },
    ]
    edges = [
        {
            "source_paper_id": "P001",
            "source_openalex_id": "W1",
            "target_id": "R1",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_venue": "NeurIPS",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P001",
            "source_openalex_id": "W1",
            "target_id": "R2",
            "target_title": "Translatotron",
            "target_year": "2019",
            "target_venue": "Interspeech",
            "target_doi": "",
            "target_arxiv_id": "",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P002",
            "source_openalex_id": "W2",
            "target_id": "R1",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_venue": "NeurIPS",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P002",
            "source_openalex_id": "W2",
            "target_id": "R2",
            "target_title": "Translatotron",
            "target_year": "2019",
            "target_venue": "Interspeech",
            "target_doi": "",
            "target_arxiv_id": "",
            "extraction_method": "openalex",
        },
        {
            "source_paper_id": "P003",
            "source_openalex_id": "W3",
            "target_id": "R1",
            "target_title": "Attention Is All You Need",
            "target_year": "2017",
            "target_venue": "NeurIPS",
            "target_doi": "",
            "target_arxiv_id": "1706.03762",
            "extraction_method": "openalex",
        },
    ]

    graph, _ = build_citation_graph(corpus, edges)
    coupling = compute_bibliographic_coupling(
        graph, min_shared_refs=2, fallback_to_one=False
    )
    assert coupling["effective_min_shared"] == 2
    assert len(coupling["pairs"]) == 1
    assert coupling["pairs"][0]["shared_refs_count"] == 2
    assert {coupling["pairs"][0]["paper_a_id"], coupling["pairs"][0]["paper_b_id"]} == {
        "P001",
        "P002",
    }
    fallback_coupling = compute_bibliographic_coupling(graph, min_shared_refs=2)
    assert fallback_coupling["effective_min_shared"] == 1
    assert len(fallback_coupling["pairs"]) == 3

    sweep = run_sensitivity_sweep(graph, thresholds=[(1, 1), (2, 1)])
    assert len(sweep) == 2
    assert sweep[0]["nodes"] >= sweep[1]["nodes"]
    assert "modularity" in sweep[0]

    assert (
        classify_work_category("Attention Is All You Need") == "methodological_general"
    )
    assert (
        classify_work_category("Direct Speech-to-Speech Translation")
        == "topical_domain"
    )
    assert (
        classify_work_category("LSTM-Based Machine Translation for Madurese-Indonesian")
        == "topical_domain"
    )
    assert (
        summarize_cluster_theme([{"title": "Madurese-Indonesian MT using LSTM"}])
        == "Indonesian & Madurese Low-Resource MT"
    )
    desc = summarize_descriptive_stats(corpus, edges)
    assert desc["corpus_by_year"]["2023"] == 1
    assert desc["references_by_period"]["2016-2018"] == 3
    assert any(r["venue"] == "ACL" for r in desc["top_corpus_venues"])
    assert desc["top_corpus_authors"][0]["author"] in {
        "Alice Researcher",
        "Bob Author",
    }
