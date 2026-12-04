================================================================================
TUGAS PRAKTIKUM PENAMBANGAN WEB (PPW) — NOTE & BOOK 8
MODUL: CITATION NETWORK & CO-CITATION ANALYSIS (S2ST & MT)
================================================================================

Nama Mahasiswa : Achmad Ridho Faiz
NIM            : 230411100197
Topik Skripsi  : Low-Resource Speech-to-Speech Translation (Madura <-> Indonesia)
Rentang Tahun  : 2019 - 2026

1. RINGKASAN HASIL
- Korpus Unik           : 111 Artikel (82 S2ST Low-Resource, 29 Madurese NLP/MT)
- PDF Open Access       : 72 Berhasil Diunduh, 39 Gagal/Paywalled (pdf_failed.csv)
- Referensi Mentah PDF  : 2.540 Entri (pypdf)
- Busur Sitasi Unik     : 3.406 Busur (2.177 pdf+openalex, 898 openalex, 331 pdf)
- Graf Sitasi Berarah   : 2.028 Simpul, 3.406 Busur (144 sitasi internal korpus)
- Graf Kositasi (C=A^TA): 373 Simpul, 5.619 Pasangan (>= 2 rujukan bersama), 10 Klaster

2. STRUKTUR ARSIP
- 01_Metadata_Crawling/          (papers_corpus.csv/.ris, search_log.csv, queries_used.json)
- 02_PDF_Papers/                 (72 PDF + pdf_manifest.csv + pdf_failed.csv)
- 03_Extracted_References/       (references_raw_pdf.csv, references_normalized.csv)
- 04_Citation_Cocitation_Graphs/ (citation_network.json, CSV metrik/klaster, 3 grafik PNG)
