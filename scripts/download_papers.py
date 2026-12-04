#!/usr/bin/env python3
"""Open Access PDF downloader for crawled SLR papers (arXiv, OpenAlex, Unpaywall)."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

from scripts.slr_common import (
    POLITE_EMAIL,
    POLITE_USER_AGENT,
    CrawlRefusalError,
    extract_arxiv_id,
    normalize_doi,
    polite_get_json,
    read_csv_rows,
    sanitize_filename,
    write_csv_rows,
)

logger = logging.getLogger(__name__)


def resolve_pdf_candidates(
    session: requests.Session,
    record: dict[str, str],
    *,
    email: str,
    cache_dir: Path | None = None,
) -> list[str]:
    """Build ordered list of candidate Open Access PDF URLs for a paper record."""
    candidates: list[str] = []

    direct_url = (record.get("pdf_url") or "").strip()
    if direct_url:
        candidates.append(direct_url)

    doi = normalize_doi(record.get("doi", ""))
    arxiv_id = (
        (record.get("arxiv_id") or "").strip()
        or extract_arxiv_id(doi)
        or extract_arxiv_id(direct_url)
    )
    if arxiv_id:
        arxiv_pdf = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        if arxiv_pdf not in candidates:
            candidates.append(arxiv_pdf)

    if doi and not direct_url:
        oa_url = f"https://api.openalex.org/works/https://doi.org/{doi}"
        try:
            data: dict[str, Any] = polite_get_json(
                session,
                oa_url,
                params={"mailto": email},
                delay=1.0,
                cache_dir=cache_dir,
            )
            best_oa = data.get("best_oa_location") or {}
            if best_oa.get("pdf_url"):
                candidates.append(str(best_oa["pdf_url"]))
            prim = data.get("primary_location") or {}
            if prim.get("is_oa") and prim.get("pdf_url"):
                candidates.append(str(prim["pdf_url"]))
            landing = str(
                best_oa.get("landing_page_url") or prim.get("landing_page_url") or ""
            )
            if "aclanthology.org/" in landing and not landing.endswith(".pdf"):
                candidates.append(landing.rstrip("/") + ".pdf")
        except (requests.RequestException, CrawlRefusalError) as exc:
            logger.debug("OpenAlex PDF lookup failed for %s: %s", doi, exc)

        unpaywall_url = f"https://api.unpaywall.org/v2/{doi}"
        try:
            up_data: dict[str, Any] = polite_get_json(
                session,
                unpaywall_url,
                params={"email": email},
                delay=1.0,
                cache_dir=cache_dir,
            )
            best_up = up_data.get("best_oa_location") or {}
            if best_up.get("url_for_pdf"):
                candidates.append(str(best_up["url_for_pdf"]))
        except (requests.RequestException, CrawlRefusalError) as exc:
            logger.debug("Unpaywall PDF lookup failed for %s: %s", doi, exc)

    deduped: list[str] = []
    for url in candidates:
        if url and url not in deduped:
            deduped.append(url)
    return deduped


def download_pdf(
    session: requests.Session,
    url: str,
    target_path: Path,
    *,
    delay: float = 1.0,
) -> tuple[bool, str]:
    """Download a PDF politely and verify %PDF header and minimum 50 KB size."""
    headers = {
        "User-Agent": POLITE_USER_AGENT,
        "Accept": "application/pdf,application/octet-stream,*/*",
    }
    try:
        with session.get(
            url, headers=headers, stream=True, timeout=30, allow_redirects=True
        ) as resp:
            if resp.status_code in (403, 429):
                return False, f"Refused (HTTP {resp.status_code})"
            if resp.status_code != 200:
                return False, f"HTTP {resp.status_code}"

            content_type = resp.headers.get("Content-Type", "").lower()
            chunks = resp.iter_content(chunk_size=8192)
            first_chunk = next(chunks, b"")

            if not first_chunk.startswith(b"%PDF") and "pdf" not in content_type:
                return False, "Non-PDF response (paywall/landing page)"

            target_path.parent.mkdir(parents=True, exist_ok=True)
            with open(target_path, "wb") as f:
                f.write(first_chunk)
                for chunk in chunks:
                    if chunk:
                        f.write(chunk)

            if target_path.stat().st_size < 50_000:
                target_path.unlink()
                return False, "File too small (< 50 KB)"

            time.sleep(max(1.0, delay))
            return True, "ok"
    except (requests.RequestException, OSError) as exc:
        logger.debug("Failed downloading PDF from %s: %s", url, exc)
        if target_path.exists():
            target_path.unlink()
        return False, f"Network/IO error: {type(exc).__name__}"


def main() -> None:
    """CLI entrypoint for downloading Open Access PDFs from crawled metadata."""
    parser = argparse.ArgumentParser(
        description="Download Open Access PDFs politely and log failed/paywalled papers."
    )
    parser.add_argument(
        "--input",
        default="data/Web-Mining/s2st/slr/papers_corpus.csv",
        help="Path to crawled corpus CSV",
    )
    parser.add_argument(
        "--out-pdf",
        default="data/Web-Mining/s2st/pdf",
        help="Output folder for downloaded PDFs",
    )
    parser.add_argument(
        "--out-log",
        default="data/Web-Mining/s2st/pdf_failed.csv",
        help="Output CSV path for failed downloads",
    )
    parser.add_argument(
        "--out-manifest",
        default="data/Web-Mining/s2st/pdf_manifest.csv",
        help="Output CSV mapping paper_id to local PDF path and retrieval status",
    )
    parser.add_argument(
        "--cache-dir",
        default="data/Web-Mining/s2st/cache",
        help="Cache directory for API metadata lookups",
    )
    parser.add_argument(
        "--email",
        default=POLITE_EMAIL,
        help="Email for OpenAlex / Unpaywall polite pool",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Minimum polite delay in seconds between downloads (>= 1.0s)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Optional cap on number of papers to process (0 = all)",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        sys.exit(f"Input file not found: {input_path}")

    out_pdf_dir = Path(args.out_pdf)
    out_pdf_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.cache_dir)

    records = read_csv_rows(input_path)
    if args.limit > 0:
        records = records[: args.limit]

    session = requests.Session()
    refused_hosts: set[str] = set()
    sukses_count = 0
    gagal_records: list[dict[str, str]] = []
    manifest_records: list[dict[str, str]] = []

    print(f"Processing {len(records)} references from {input_path}...", flush=True)

    for idx, rec in enumerate(records, start=1):
        paper_id = (rec.get("paper_id") or f"P{idx:03d}").strip()
        title = (rec.get("title") or f"paper_{idx}").strip()
        doi = normalize_doi(rec.get("doi", ""))
        journal = rec.get("journal", "")
        year = rec.get("year", "")
        target_pdf = out_pdf_dir / f"{paper_id}_{sanitize_filename(title)}.pdf"
        doi_url = f"https://doi.org/{doi}" if doi else ""

        if target_pdf.exists() and target_pdf.stat().st_size >= 50_000:
            sukses_count += 1
            manifest_records.append(
                {
                    "paper_id": paper_id,
                    "title": title,
                    "doi": doi,
                    "pdf_path": str(target_pdf),
                    "pdf_url": rec.get("pdf_url", ""),
                    "status": "cached_pdf",
                }
            )
            continue

        candidates = resolve_pdf_candidates(
            session, rec, email=args.email, cache_dir=cache_dir
        )
        downloaded = False
        used_url = ""
        last_reason = "No Open Access PDF URL found"

        for url in candidates:
            host = urlparse(url).netloc.lower()
            if host in refused_hosts:
                last_reason = f"Host previously refused access ({host})"
                continue
            ok, reason = download_pdf(session, url, target_pdf, delay=args.delay)
            if ok:
                downloaded = True
                used_url = url
                break
            last_reason = reason
            if reason.startswith(("Refused (HTTP 403)", "Refused (HTTP 429)")):
                refused_hosts.add(host)

        if downloaded:
            sukses_count += 1
            print(f"[{idx}/{len(records)}] [OK] {target_pdf.name}", flush=True)
            manifest_records.append(
                {
                    "paper_id": paper_id,
                    "title": title,
                    "doi": doi,
                    "pdf_path": str(target_pdf),
                    "pdf_url": used_url,
                    "status": "downloaded",
                }
            )
        else:
            print(
                f"[{idx}/{len(records)}] [SKIP] {paper_id}: {last_reason}", flush=True
            )
            gagal_records.append(
                {
                    "paper_id": paper_id,
                    "judul": title,
                    "doi": doi,
                    "jurnal": journal,
                    "tahun": year,
                    "alasan": last_reason,
                    "tautan_doi": doi_url,
                }
            )
            manifest_records.append(
                {
                    "paper_id": paper_id,
                    "title": title,
                    "doi": doi,
                    "pdf_path": "",
                    "pdf_url": candidates[0] if candidates else "",
                    "status": f"failed: {last_reason}",
                }
            )

    write_csv_rows(
        Path(args.out_log),
        gagal_records,
        ["paper_id", "judul", "doi", "jurnal", "tahun", "alasan", "tautan_doi"],
    )
    write_csv_rows(
        Path(args.out_manifest),
        manifest_records,
        ["paper_id", "title", "doi", "pdf_path", "pdf_url", "status"],
    )
    print(
        f"PDF Summary: total={len(records)}, downloaded={sukses_count}, failed={len(gagal_records)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
