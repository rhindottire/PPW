"""Generate and execute notebook/book/book-8.ipynb for S2ST Citation Analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
NOTEBOOK_FILE = BASE_DIR / "notebook" / "book" / "book-8.ipynb"


def _md(source: str) -> dict[str, Any]:
    """Create a Jupyter markdown cell."""
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in source.splitlines()][:-1]
        + [source.splitlines()[-1]]
        if source
        else [],
    }


def _code(source: str) -> dict[str, Any]:
    """Create a Jupyter code cell."""
    lines = source.splitlines()
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in lines[:-1]] + [lines[-1]] if lines else [],
    }


def build_cells() -> list[dict[str, Any]]:
    """Build ordered markdown and code cells for Book 8."""
    cells: list[dict[str, Any]] = []

    cells.append(
        _md(
            "# Citation Network Analysis\n"
            "\n"
            "Analisis jaringan sitasi dan kositasi literatur ilmiah untuk topik **Low-Resource "
            "Speech-to-Speech Translation (S2ST) & Machine Translation (MT)** dengan fokus riset "
            "**Bahasa Madura ↔ Bahasa Indonesia** (rentang publikasi 2019–2026)."
        )
    )

    cells.append(
        _md(
            "## Crawling Ethics and Scope\n"
            "\n"
            "Pengumpulan metadata dan berkas PDF *Open Access* dijalankan melalui API resmi "
            "**OpenAlex** dan **arXiv** (serta dukungan opsional Scopus API bila kunci tersedia) "
            "dengan mematuhi etika perayapan:\n"
            "\n"
            "- **Identitas Jujur**: Menyertakan `User-Agent` resmi (`PPW-S2ST-CitationBot/1.0`) "
            "dan parameter kontak *polite pool* (`mailto:230411100197@student.trunojoyo.ac.id`).\n"
            "- **Jeda Sopan & Caching**: Memberikan jeda minimal **1,0 detik** untuk OpenAlex/"
            "Unpaywall dan **3,0 detik** untuk arXiv, tanpa ledakan paralel, disertai cache "
            "lokal agar tidak mengulang permintaan.\n"
            "- **Kepatuhan Penolakan**: Berhenti seketika ketika server menolak akses (`HTTP 403` "
            "atau `HTTP 429`), serta hanya mengunduh berkas PDF *Open Access* yang sah."
        )
    )

    cells.append(
        _code(
            "import json\n"
            "from pathlib import Path\n\n"
            "import pandas as pd\n"
            "from IPython.display import Image\n\n"
            "S2ST_DIR = Path('../../data/Web-Mining/s2st')\n"
            "search_log = pd.read_csv(S2ST_DIR / 'slr' / 'search_log.csv', encoding='utf-8-sig')\n"
            "search_log"
        )
    )

    cells.append(
        _md(
            "Log pencarian mengonfirmasi dua jalur kueri berjalan lancar: jalur utama **S2ST "
            "Low-Resource** menjaring 163 kandidat di OpenAlex (diambil 60 teratas berdasarkan "
            "relevansi) dan 55 pracetak di arXiv, sedangkan jalur pendamping **Bahasa Madura "
            "NLP/MT/Speech** menjaring seluruh 29 publikasi yang relevan di OpenAlex."
        )
    )

    cells.append(_md("## Dual Track Corpus"))

    cells.append(
        _code(
            "corpus_df = pd.read_csv(S2ST_DIR / 'slr' / 'papers_corpus.csv', encoding='utf-8-sig')\n"
            "track_summary = (\n"
            "    corpus_df.assign(\n"
            "        has_pdf_url=corpus_df['pdf_url'].fillna('').ne(''),\n"
            "        has_abstract=corpus_df['abstract'].fillna('').ne(''),\n"
            "    )\n"
            "    .groupby('track', as_index=False)\n"
            "    .agg(\n"
            "        total_papers=('paper_id', 'count'),\n"
            "        year_min=('year', 'min'),\n"
            "        year_max=('year', 'max'),\n"
            "        with_pdf_url=('has_pdf_url', 'sum'),\n"
            "        with_abstract=('has_abstract', 'sum'),\n"
            "    )\n"
            ")\n"
            "track_summary"
        )
    )

    cells.append(
        _md(
            "Setelah penggabungan duplikat berdasarkan DOI, arXiv ID, dan kemiripan judul "
            "(termasuk penyatuan pracetak arXiv dengan versi konferensi yang selisih 1 tahun), "
            "terbentuk korpus unik sebanyak **111 makalah** (82 pada jalur S2ST *low-resource* "
            "dan 29 pada jalur Bahasa Madura), seluruhnya memiliki pengenal OpenAlex."
        )
    )

    cells.append(_md("## Open Access PDF Retrieval"))

    cells.append(
        _code(
            "manifest_df = pd.read_csv(S2ST_DIR / 'pdf_manifest.csv', encoding='utf-8-sig')\n"
            "manifest_df['status_group'] = manifest_df['status'].apply(\n"
            "    lambda s: 'downloaded_or_cached' if s in ('downloaded', 'cached_pdf') "
            "else str(s).split(':')[0]\n"
            ")\n"
            "retrieval_summary = (\n"
            "    manifest_df.groupby('status_group', as_index=False)\n"
            "    .agg(paper_count=('paper_id', 'count'))\n"
            "    .sort_values('paper_count', ascending=False)\n"
            ")\n"
            "retrieval_summary"
        )
    )

    cells.append(
        _md(
            "Pengunduhan otomatis melalui arXiv, OpenAlex OA, ACL Anthology, dan Unpaywall "
            "berhasil menyimpan **72 berkas PDF utuh** (64,9% dari korpus) yang lolos "
            "validasi header `%PDF` dan ukuran minimal 50 KB, sedangkan 39 makalah sisanya "
            "terkendala paywall komersial, halaman pendaratan non-PDF, atau penolakan `HTTP 403`."
        )
    )

    cells.append(_md("## Hybrid Reference Extraction"))

    cells.append(
        _code(
            "raw_pdf_df = pd.read_csv(\n"
            "    S2ST_DIR / 'citations' / 'references_raw_pdf.csv', encoding='utf-8-sig'\n"
            ")\n"
            "norm_refs_df = pd.read_csv(\n"
            "    S2ST_DIR / 'citations' / 'references_normalized.csv', encoding='utf-8-sig'\n"
            ")\n"
            "method_counts = (\n"
            "    norm_refs_df.groupby('extraction_method', as_index=False)\n"
            "    .agg(\n"
            "        citation_edges=('target_id', 'count'),\n"
            "        unique_sources=('source_paper_id', 'nunique'),\n"
            "        unique_targets=('target_id', 'nunique'),\n"
            "    )\n"
            "    .sort_values('citation_edges', ascending=False)\n"
            ")\n"
            "method_counts"
        )
    )

    cells.append(
        _md(
            "Pendekatan *hybrid* berhasil mengekstrak **2.540 entri daftar pustaka mentah** dari "
            "72 berkas PDF, lalu menormalisasi dan merekonsiliasikannya dengan data `referenced_works` "
            "OpenAlex serta korpus internal menjadi **3.406 busur sitasi terarah yang unik**. "
            "Sebanyak **2.177 busur** berasal dari kecocokan langsung teks PDF dan OpenAlex/"
            "korpus (`pdf+openalex`), **898 busur** melengkapi artikel ber-*paywall* lewat "
            "OpenAlex, dan **331 busur** berasal murni dari PDF."
        )
    )

    cells.append(_md("### Raw vs Normalized References"))

    cells.append(
        _code(
            "p1_raw = raw_pdf_df[raw_pdf_df['paper_id'] == 'P001'].copy()\n"
            "p1_norm = norm_refs_df[\n"
            "    (norm_refs_df['source_paper_id'] == 'P001')\n"
            "    & (norm_refs_df['extraction_method'] == 'pdf+openalex')\n"
            "].copy()\n"
            "p1_norm['norm_key'] = p1_norm['target_arxiv_id'].fillna('').where(\n"
            "    p1_norm['target_arxiv_id'].fillna('').ne(''),\n"
            "    p1_norm['target_doi'].fillna(''),\n"
            ")\n"
            "p1_raw['raw_key'] = p1_raw['arxiv_id'].fillna('').where(\n"
            "    p1_raw['arxiv_id'].fillna('').ne(''),\n"
            "    p1_raw['doi'].fillna(''),\n"
            ")\n"
            "before_after = (\n"
            "    p1_raw[p1_raw['raw_key'].ne('')]\n"
            "    .merge(p1_norm, left_on='raw_key', right_on='norm_key', how='inner')\n"
            "    .drop_duplicates(subset=['target_id'])\n"
            "    .head(5)\n"
            ")\n"
            "pd.DataFrame({\n"
            "    'ref_no': before_after['ref_index'].values,\n"
            "    'raw_pdf_snippet': before_after['raw_reference'].str.slice(0, 68).values,\n"
            "    'normalized_id': before_after['target_id'].values,\n"
            "    'canonical_title': before_after['target_title'].str.slice(0, 56).values,\n"
            "    'method': before_after['extraction_method'].values,\n"
            "})"
        )
    )

    cells.append(
        _md(
            "Tabel sebelum-sesudah pada makalah `P001` memperlihatkan bagaimana teks sitasi "
            "mentah PDF yang beragam format penulisannya (termasuk kasus ketika pemecah tanda "
            "titik mengira nama konferensi sebagai judul) berhasil dicocokkan ke pengenal kanonik "
            "`target_id` OpenAlex yang seragam sehingga tidak pecah menjadi simpul ganda."
        )
    )

    cells.append(_md("## Directed Citation Graph"))

    cells.append(
        _code(
            "with open(S2ST_DIR / 'graphs' / 'citation_network.json', encoding='utf-8') as f:\n"
            "    net_summary = json.load(f)\n"
            "top_cited_df = pd.read_csv(\n"
            "    S2ST_DIR / 'graphs' / 'top_cited_papers.csv', encoding='utf-8-sig'\n"
            ")\n"
            "top_cited_df[\n"
            "    ['node_id', 'year', 'in_degree', 'pagerank', 'role', 'title']\n"
            "].head(12)"
        )
    )

    cells.append(
        _md(
            "Graf sitasi berarah memiliki **2.028 simpul** dan **3.406 busur** (kepadatan "
            "0,000829), termasuk **144 sitasi internal antar-makalah korpus**. Tiga karya yang "
            "paling banyak dirujuk (*in-degree* tertinggi) adalah *Direct Speech-to-Speech "
            "Translation with a Sequence-to-Sequence Model* (Translatotron, 2019: 37 sitasi), "
            "metrik *BLEU* (2001: 34 sitasi), *Translatotron 2* (2022: 30 sitasi), serta "
            "*Attention Is All You Need* (2017: 30 sitasi)."
        )
    )

    cells.append(
        _code("Image(filename=str(S2ST_DIR / 'graphs' / 'fig_directed_citation.png'))")
    )

    cells.append(
        _md(
            "Visualisasi graf sitasi berarah memperlihatkan dua pandangan pelengkap. Panel kiri "
            "menunjukkan bagaimana makalah **Track 2 Bahasa Madura (oranye)** mengarah terutama "
            "ke fondasi MT dan evaluasi (*BLEU*, *Attention Is All You Need*), sementara "
            "makalah **Track 1 S2ST (biru)** merujuk luas ke keluarga *Translatotron*, *HuBERT*, "
            "*Discrete Units*, *CVSS*, dan *Whisper*. Panel kanan menampilkan subgraf sitasi "
            "internal antarkomponen terbesar di dalam 111 makalah korpus kita sendiri."
        )
    )

    cells.append(_md("## Co-Citation Analysis"))

    cells.append(_md("### Top Reference Pairs"))

    cells.append(
        _code(
            "cocite_pairs_df = pd.read_csv(\n"
            "    S2ST_DIR / 'graphs' / 'cocitation_pairs.csv', encoding='utf-8-sig'\n"
            ")\n"
            "cocite_pairs_df[\n"
            "    [\n"
            "        'paper_a_title',\n"
            "        'paper_a_year',\n"
            "        'paper_b_title',\n"
            "        'paper_b_year',\n"
            "        'cocitation_count',\n"
            "        'salton_cosine',\n"
            "    ]\n"
            "].head(12)"
        )
    )

    cells.append(
        _md(
            "Matriks kositasi $C = A^T A$ berukuran $107 \\times 400$ menghasilkan **373 simpul** "
            "dan **5.619 pasangan kositasi** dengan ambang minimal 2 rujukan bersama. Pasangan "
            "paling kuat adalah **Translatotron (2019) ↔ Translatotron 2 (2022)** (25 makalah "
            "perujuk bersama, *Salton cosine* 0,7504), disusul **Translatotron (2019) ↔ HuBERT "
            "(2021)** (22 makalah) dan **Translatotron (2019) ↔ Direct S2ST with Discrete Units "
            "(2022)** (21 makalah)."
        )
    )

    cells.append(
        _code("Image(filename=str(S2ST_DIR / 'graphs' / 'fig_cocitation_heatmap.png'))")
    )

    cells.append(
        _md(
            "Peta panas 15 besar kositasi memperlihatkan blok intensitas gelap pada irisan "
            "karya *direct/textless S2ST* (Translatotron, Translatotron 2, HuBERT, Discrete "
            "Units, CVSS, Textless S2ST) serta blok fondasi umum MT/evaluasi (*Attention Is "
            "All You Need*, *BLEU*, *SacreBLEU*, *MuST-C*)."
        )
    )

    cells.append(_md("### Venue Cocitation Patterns"))

    cells.append(
        _code(
            "cocite_venues_df = pd.read_csv(\n"
            "    S2ST_DIR / 'graphs' / 'cocitation_venues.csv', encoding='utf-8-sig'\n"
            ")\n"
            "cocite_venues_df.head(10)"
        )
    )

    cells.append(
        _md(
            "Pada tingkat kanal publikasi (*venue*), pasangan konferensi dan repositori yang "
            "paling sering dirujuk bersamaan adalah **Interspeech ↔ arXiv** (bobot 650), "
            "**Interspeech ↔ NeurIPS** (414), **ACL ↔ arXiv** (410), dan **Interspeech ↔ ACL** "
            "(377). Hal ini menegaskan sifat interdisipliner S2ST yang memadukan komunitas "
            "pemrosesan sinyal bicara (Interspeech/ICASSP) dan NLP/Machine Learning (ACL/NeurIPS)."
        )
    )

    cells.append(_md("### Research Community Clusters"))

    cells.append(
        _code("Image(filename=str(S2ST_DIR / 'graphs' / 'fig_cocitation_network.png'))")
    )

    cells.append(
        _md(
            "Visualisasi 30 simpul teratas graf kositasi memisahkan tiga komunitas inti dengan "
            "jelas: **Cluster 1 (biru)** yang berpusat pada *direct/discrete-unit S2ST*, "
            "**Cluster 2 (oranye)** yang berisi arsitektur Transformer dasar, korpus S2TT, dan "
            "metrik BLEU, serta **Cluster 3 (hijau)** yang diwakili model ASR berskala besar "
            "(*Whisper*)."
        )
    )

    cells.append(
        _code(
            "cocite_nodes_df = pd.read_csv(\n"
            "    S2ST_DIR / 'graphs' / 'cocitation_nodes.csv', encoding='utf-8-sig'\n"
            ")\n"
            "cluster_summary = (\n"
            "    cocite_nodes_df.groupby('community_id', as_index=False)\n"
            "    .agg(\n"
            "        node_count=('node_id', 'count'),\n"
            "        max_weighted_cocite=('weighted_cocitation', 'max'),\n"
            "        max_betweenness=('betweenness_centrality', 'max'),\n"
            "        lead_paper=('title', 'first'),\n"
            "    )\n"
            "    .sort_values('node_count', ascending=False)\n"
            ")\n"
            "cluster_summary"
        )
    )

    cells.append(
        _md(
            "Deteksi komunitas *greedy modularity* mengidentifikasi **10 klaster** di seluruh "
            "373 simpul kositasi, dengan 4 klaster besar utama: **Cluster 1** (158 simpul: "
            "Direct/Discrete-Unit S2ST), **Cluster 2** (133 simpul: Fondasi Transformer & S2TT), "
            "**Cluster 3** (53 simpul: Whisper & Back-Translation), dan **Cluster 4** (14 simpul: "
            "Ekosistem NLP/MT Regional Indonesia & Bahasa Madura)."
        )
    )

    cells.append(_md("### Madurese Thesis Positioning"))

    cells.append(
        _code(
            "madurese_cluster = cocite_nodes_df[cocite_nodes_df['community_id'] == 4][\n"
            "    ['year', 'in_degree', 'weighted_cocitation', 'betweenness_centrality', 'title']\n"
            "]\n"
            "madurese_cluster"
        )
    )

    cells.append(
        _md(
            "Klaster 4 menyingkap posisi riset **Madura ↔ Indonesia** secara langsung: "
            "*LSTM-Based Machine Translation for Madurese-Indonesian* (2023) memiliki bobot "
            "kositasi tertinggi di klaster ini (**28**) dan menjadi simpul jembatan (*betweenness "
            "centrality* **0,0453**, peringkat ke-7 tertinggi di seluruh jaringan) yang "
            "menghubungkan riset lokal (*NusaX*, *NusaWrites*, *MadureseSet*, *IndoNLU*, *mECS*) "
            "ke fondasi Transformer dan BLEU. Di sisi lain, belum ada jembatan kositasi langsung "
            "yang kuat antara Klaster 4 dan Klaster 1 (*Direct/Textless S2ST*), yang menjadi "
            "peluang kebaruan utama untuk skripsi S2ST Bahasa Madura ↔ Indonesia."
        )
    )

    cells.append(
        _md(
            "## Conclusion\n"
            "\n"
            "1. **Crawling & Pengunduhan PDF**: Kueri 2-jalur menjaring **111 makalah unik** "
            "(82 S2ST *low-resource*, 29 Bahasa Madura/Indonesia NLP-MT) dengan **72 PDF *Open "
            "Access*** terunduh valid.\n"
            "2. **Ekstraksi Referensi Hybrid**: Sebanyak **2.540 referensi mentah PDF** berhasil "
            "diekstrak dan direkonsiliasikan dengan OpenAlex serta korpus menjadi **3.406 busur "
            "sitasi unik** (`2.177 pdf+openalex`, `898 openalex`, `331 pdf`).\n"
            "3. **Graf Sitasi & Analisis Kositasi**: Matriks $C = A^T A$ membentuk jaringan "
            "kositasi **373 simpul dan 5.619 pasangan** dalam 10 komunitas, dipimpin pasangan "
            "*Translatotron (2019) ↔ Translatotron 2 (2022)* (25 kositasi) serta menampakkan "
            "celah riset yang jelas antara klaster MT Bahasa Madura–Indonesia dan klaster "
            "*Direct/Textless S2ST*."
        )
    )

    return cells


def main() -> None:
    """Write notebook/book/book-8.ipynb with enWebmining kernelspec."""
    cells = build_cells()
    for idx, cell in enumerate(cells):
        cell["id"] = f"book8-{idx:02d}"
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "enWebmining",
                "language": "python",
                "name": "enwebmining",
            },
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.14.7",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    NOTEBOOK_FILE.parent.mkdir(parents=True, exist_ok=True)
    NOTEBOOK_FILE.write_text(
        json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {NOTEBOOK_FILE}")


if __name__ == "__main__":
    main()
