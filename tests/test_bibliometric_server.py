"""FastAPI endpoint and PDF upload integration tests for the bibliometric workbench."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from deploy.bibliometric_server import create_app


def _build_minimal_pdf_bytes(lines: list[str]) -> bytes:
    """Create a valid minimal single-page Type1 Helvetica PDF containing ASCII lines."""
    text_cmds = ["BT", "/F1 10 Tf", "50 740 Td", "14 TL"]
    for line in lines:
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        text_cmds.append(f"({safe}) Tj T*")
    text_cmds.append("ET")
    stream_bytes = "\n".join(text_cmds).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)


def test_bibliometric_api_endpoints_and_pdf_upload() -> None:
    app = create_app(Path("data/Web-Mining/s2st"))
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["status"] == "ok"
    assert h_json["corpus_papers"] == 111
    assert h_json["cocitation_nodes"] == 373
    assert h_json["coupling_nodes"] == 82

    root_page = client.get("/")
    assert root_page.status_code == 200
    assert "Studio Bibliometrik" in root_page.text

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    ov_json = ov.json()
    assert ov_json["cocitation_graph"]["modularity"] > 0
    assert ov_json["bibliographic_coupling"]["modularity"] > 0
    assert len(ov_json["sensitivity_analysis"]) == 5
    hm = ov_json["cocitation_heatmap"]
    assert len(hm["nodes"]) == 15
    assert len(hm["matrix"]) == 15
    qc = ov_json["query_context"]
    assert "track1_s2st_low_resource" in qc["tracks"]
    assert "track2_madurese_mt_speech" in qc["tracks"]
    assert len(qc["search_log"]) >= 2

    for mode in ("cocitation", "coupling", "directed"):
        net = client.get(f"/api/network?mode={mode}&max_nodes=36&sampling=stratified")
        assert net.status_code == 200
        n_json = net.json()
        assert n_json["mode"] == mode
        assert len(n_json["nodes"]) > 0
        assert len(n_json["clusters"]) > 0
        if mode == "cocitation":
            assert any(n["community_id"] == 5 for n in n_json["nodes"])
            assert "backbone" in n_json["links"][0]
            assert (
                n_json["stats"]["backbone_edges"] <= n_json["stats"]["rendered_edges"]
            )

    bad = client.post(
        "/api/upload-pdf",
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert bad.status_code == 400

    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "1. Introduction",
            "Speech-to-speech translation enables direct unwritten communication.",
            "References",
            "[1] A. Vaswani et al. Attention Is All You Need. NeurIPS 2017. arXiv:1706.03762.",
            "[2] Y. Jia et al. Direct speech-to-speech translation with a sequence-to-sequence model. Interspeech 2019.",
        ]
    )
    up = client.post(
        "/api/upload-pdf",
        files={"file": ("sample_s2st.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 200
    up_json = up.json()
    assert up_json["extracted_count"] >= 2
    assert up_json["matched_known_count"] >= 1
    assert len(up_json["closest_corpus_papers"]) >= 1
