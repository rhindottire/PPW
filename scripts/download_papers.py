#!/usr/bin/env python3
"""scripts/download_papers.py.

Otomasi pengunduhan berkas PDF dari hasil crawling SLR (OpenAlex + Unpaywall)
dan rekapitulasi artikel ilmiah yang gagal diunduh (terkunci paywall).
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    sys.exit("Modul 'requests' belum terpasang. Jalankan: pip install requests")

logger = logging.getLogger(__name__)


def sanitize_filename(name: str, max_length: int = 80) -> str:
    """Bersihkan nama berkas dari karakter yang tidak valid."""
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name)
    cleaned = re.sub(r"\s+", "_", cleaned.strip())
    return cleaned[:max_length]


def normalize_doi(doi: str) -> str:
    """Normalisasi tautan DOI menjadi string murni (10.xxxx/yyyy)."""
    if not doi:
        return ""
    doi = doi.strip().lower()
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi)


def get_oa_pdf_url(session: requests.Session, doi: str, email: str = "") -> str:
    """Cari tautan PDF Open Access via OpenAlex & Unpaywall API."""
    if not doi:
        return ""

    contact_email = email or "230411100197@student.trunojoyo.ac.id"

    # 1. Coba OpenAlex API
    openalex_url = f"https://api.openalex.org/works/https://doi.org/{doi}"
    headers = {"User-Agent": f"PPW-Downloader/1.0 (mailto:{contact_email})"}
    try:
        resp = session.get(openalex_url, headers=headers, timeout=15)
        if resp.status_code == 200:
            data: dict[str, Any] = resp.json()
            best_oa = data.get("best_oa_location") or {}
            if best_oa.get("pdf_url"):
                return str(best_oa["pdf_url"])

            prim = data.get("primary_location") or {}
            if prim.get("is_oa") and prim.get("pdf_url"):
                return str(prim["pdf_url"])
    except requests.RequestException as e:
        logger.debug("OpenAlex request error for DOI %s: %s", doi, e)

    # 2. Coba Unpaywall API sebagai cadangan
    unpaywall_url = f"https://api.unpaywall.org/v2/{doi}?email={contact_email}"
    try:
        resp = session.get(unpaywall_url, timeout=15)
        if resp.status_code == 200:
            up_data: dict[str, Any] = resp.json()
            best_up = up_data.get("best_oa_location") or {}
            pdf_url = best_up.get("url_for_pdf")
            if pdf_url:
                return str(pdf_url)
    except requests.RequestException as e:
        logger.debug("Unpaywall request error for DOI %s: %s", doi, e)

    return ""


def download_pdf(session: requests.Session, url: str, target_path: Path) -> bool:
    """Unduh berkas PDF dan verifikasi integritas header %PDF- (min 50 KB)."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like"
            " Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        with session.get(
            url, headers=headers, stream=True, timeout=30, allow_redirects=True
        ) as resp:
            if resp.status_code != 200:
                return False

            content_type = resp.headers.get("Content-Type", "").lower()
            chunks = resp.iter_content(chunk_size=8192)
            first_chunk = next(chunks, b"")

            if not first_chunk.startswith(b"%PDF") and "pdf" not in content_type:
                return False

            with open(target_path, "wb") as f:
                f.write(first_chunk)
                for chunk in chunks:
                    if chunk:
                        f.write(chunk)

            # Validasi ukuran: berkas PDF ilmiah minimal 50 KB
            if target_path.stat().st_size < 50_000:
                target_path.unlink()
                return False

            return True
    except (requests.RequestException, OSError) as e:
        logger.debug("Gagal mengunduh PDF dari %s: %s", url, e)
        if target_path.exists():
            target_path.unlink()
        return False


def main() -> None:
    """Fungsi utama downloader."""
    parser = argparse.ArgumentParser(
        description="Unduh PDF Open Access dan catat paper paywalled."
    )
    parser.add_argument(
        "--input",
        default="data/Web-Mining/hasil_slr/hasil_gabungan.csv",
        help="Path ke berkas CSV hasil crawling",
    )
    parser.add_argument(
        "--out-pdf",
        default="data/Web-Mining/pdf",
        help="Folder penyimpanan berkas PDF",
    )
    parser.add_argument(
        "--out-log",
        default="data/Web-Mining/pdf_gagal_unduh.csv",
        help="Path berkas CSV log paper gagal unduh",
    )
    parser.add_argument(
        "--email",
        default="230411100197@student.trunojoyo.ac.id",
        help="Email polite pool OpenAlex / Unpaywall",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        sys.exit(f"Berkas masukan {input_path} tidak ditemukan!")

    out_pdf_dir = Path(args.out_pdf)
    out_pdf_dir.mkdir(parents=True, exist_ok=True)

    out_log_path = Path(args.out_log)
    out_log_path.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()

    with open(input_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        records = list(reader)

    print(
        f"Memproses {len(records)} referensi dari {input_path}...",
        flush=True,
    )

    sukses_count = 0
    gagal_records: list[dict[str, str]] = []

    for idx, rec in enumerate(records, start=1):
        title = rec.get("title", f"paper_{idx}").strip()
        doi = normalize_doi(rec.get("doi", ""))
        journal = rec.get("journal", "")
        year = rec.get("year", "")
        safe_title = sanitize_filename(title)
        target_pdf = out_pdf_dir / f"{idx:03d}_{safe_title}.pdf"

        doi_url = f"https://doi.org/{doi}" if doi else ""

        print(
            f"[{idx}/{len(records)}] Memeriksa: {title[:60]}...",
            flush=True,
        )

        # Lewati jika sudah terunduh dan valid
        if target_pdf.exists() and target_pdf.stat().st_size >= 50_000:
            print(f"  [SUDAH ADA] {target_pdf.name}")
            sukses_count += 1
            continue

        pdf_url = get_oa_pdf_url(session, doi, args.email)
        downloaded = False

        if pdf_url:
            print(f"  -> Tautan OA ditemukan: {pdf_url[:70]}...")
            downloaded = download_pdf(session, pdf_url, target_pdf)

        if downloaded:
            print(f"  [SUKSES] Disimpan ke {target_pdf.name}")
            sukses_count += 1
        else:
            alasan = (
                "Terkunci Paywall (Bukan Open Access)"
                if not pdf_url
                else "Gagal Unduh / Akses Dibatasi Penerbit"
            )
            print(f"  [GAGAL] {alasan}")
            gagal_records.append(
                {
                    "nomor": str(idx),
                    "judul": title,
                    "doi": doi,
                    "jurnal": journal,
                    "tahun": year,
                    "alasan": alasan,
                    "tautan_doi": doi_url,
                }
            )

        time.sleep(0.5)

    with open(out_log_path, "w", newline="", encoding="utf-8-sig") as f:
        fieldnames = [
            "nomor",
            "judul",
            "doi",
            "jurnal",
            "tahun",
            "alasan",
            "tautan_doi",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(gagal_records)

    print("\n" + "=" * 50)
    print("REKAPITULASI PENGUNDUHAN PDF:")
    print(f"  Total Referensi        : {len(records)}")
    print(f"  PDF Berhasil Diunduh   : {sukses_count}")
    print(f"  Paper Gagal (Paywalled): {len(gagal_records)}")
    print(f"  Folder PDF             : {out_pdf_dir.resolve()}")
    print(f"  Laporan Gagal Unduh    : {out_log_path.resolve()}")
    print("=" * 50)


if __name__ == "__main__":
    main()
