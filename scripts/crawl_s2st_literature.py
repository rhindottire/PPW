"""Multi-source polite literature crawler for S2ST & Machine Translation SLR."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import requests
from rapidfuzz import fuzz

from scripts.s2st_query import (
    ARXIV_TRACKS,
    OPENALEX_TRACKS,
    SCOPUS_TRACKS,
    YEAR_END,
    YEAR_START,
    build_query_manifest,
)
from scripts.slr_common import (
    POLITE_EMAIL,
    CrawlRefusalError,
    extract_arxiv_id,
    normalize_doi,
    normalize_title,
    polite_get_json,
    polite_get_text,
    reconstruct_openalex_abstract,
    write_csv_rows,
)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
ARXIV_API_URL = "https://export.arxiv.org/api/query"
SCOPUS_SEARCH_URL = "https://api.elsevier.com/content/search/scopus"

CORPUS_FIELDS = [
    "paper_id",
    "track",
    "source",
    "title",
    "abstract",
    "authors",
    "year",
    "journal",
    "doi",
    "arxiv_id",
    "openalex_id",
    "pdf_url",
    "cited_by_count",
    "referenced_works_count",
    "doc_type",
    "keywords",
]


def short_openalex_id(raw_id: str | None) -> str:
    """Convert full OpenAlex URI to short W-identifier."""
    if not raw_id:
        return ""
    return raw_id.rstrip("/").rsplit("/", 1)[-1]


def _extract_arxiv_from_openalex(work: dict[str, Any]) -> str:
    """Locate arXiv identifier from OpenAlex work IDs, DOI, or locations."""
    ids = work.get("ids") or {}
    for candidate in (ids.get("arxiv"), ids.get("doi"), work.get("doi")):
        arxiv_id = extract_arxiv_id(str(candidate or ""))
        if arxiv_id:
            return arxiv_id
    for loc in work.get("locations") or []:
        for key in ("landing_page_url", "pdf_url"):
            arxiv_id = extract_arxiv_id(str((loc or {}).get(key) or ""))
            if arxiv_id:
                return arxiv_id
    return ""


def _extract_pdf_url_from_openalex(work: dict[str, Any], arxiv_id: str) -> str:
    """Pick the best Open Access PDF URL from OpenAlex locations or arXiv fallback."""
    best_oa = work.get("best_oa_location") or {}
    if best_oa.get("pdf_url"):
        return str(best_oa["pdf_url"])

    primary = work.get("primary_location") or {}
    if primary.get("pdf_url"):
        return str(primary["pdf_url"])

    for loc in work.get("locations") or []:
        if isinstance(loc, dict) and loc.get("pdf_url"):
            return str(loc["pdf_url"])

    # ACL Anthology landing pages map cleanly to <url>.pdf
    for loc in (best_oa, primary, *(work.get("locations") or [])):
        landing = str((loc or {}).get("landing_page_url") or "")
        if "aclanthology.org/" in landing and not landing.endswith(".pdf"):
            return landing.rstrip("/") + ".pdf"

    if arxiv_id:
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    return ""


def parse_openalex_work(work: dict[str, Any], track: str) -> dict[str, str]:
    """Normalize an OpenAlex Work JSON object into the corpus schema."""
    openalex_id = short_openalex_id(str(work.get("id") or ""))
    doi = normalize_doi(str(work.get("doi") or ""))
    arxiv_id = _extract_arxiv_from_openalex(work)

    authors_list: list[str] = []
    for auth in work.get("authorships") or []:
        name = ((auth or {}).get("author") or {}).get("display_name")
        if name:
            authors_list.append(str(name))

    primary = work.get("primary_location") or {}
    source = primary.get("source") or {}
    journal = str(source.get("display_name") or "")
    if not journal and arxiv_id:
        journal = "arXiv"

    topics = [
        str(t["display_name"])
        for t in (work.get("topics") or work.get("concepts") or [])[:5]
        if isinstance(t, dict) and t.get("display_name")
    ]

    ref_works = work.get("referenced_works") or []
    return {
        "paper_id": "",
        "track": track,
        "source": "OpenAlex",
        "title": " ".join(
            str(work.get("title") or work.get("display_name") or "").split()
        ),
        "abstract": reconstruct_openalex_abstract(work.get("abstract_inverted_index")),
        "authors": "; ".join(authors_list),
        "year": str(work.get("publication_year") or ""),
        "journal": journal,
        "doi": doi,
        "arxiv_id": arxiv_id,
        "openalex_id": openalex_id,
        "pdf_url": _extract_pdf_url_from_openalex(work, arxiv_id),
        "cited_by_count": str(work.get("cited_by_count") or 0),
        "referenced_works_count": str(len(ref_works)),
        "doc_type": str(work.get("type") or ""),
        "keywords": "; ".join(topics),
    }


def fetch_openalex_track(
    session: requests.Session,
    track: str,
    query: str,
    *,
    year_start: int,
    year_end: int,
    max_results: int,
    email: str,
    cache_dir: Path,
) -> tuple[list[dict[str, str]], int]:
    """Fetch matching OpenAlex works for one query track."""
    records: list[dict[str, str]] = []
    per_page = 50
    page = 1
    total_available = 0

    while len(records) < max_results:
        params: dict[str, Any] = {
            "filter": f"title_and_abstract.search:{query},publication_year:{year_start}-{year_end}",
            "sort": "relevance_score:desc",
            "per-page": min(per_page, max_results - len(records)),
            "page": page,
            "mailto": email,
        }
        data = polite_get_json(
            session,
            OPENALEX_WORKS_URL,
            params=params,
            delay=1.0,
            cache_dir=cache_dir,
        )
        meta = data.get("meta") or {}
        if page == 1:
            total_available = int(meta.get("count") or 0)
            print(f"[OpenAlex:{track}] total matched={total_available}", flush=True)

        results = data.get("results") or []
        if not results:
            break
        for work in results:
            records.append(parse_openalex_work(work, track))
        if len(results) < params["per-page"] or len(records) >= total_available:
            break
        page += 1

    return records[:max_results], total_available


def parse_arxiv_feed(
    xml_text: str,
    track: str,
    *,
    year_start: int,
    year_end: int,
) -> tuple[list[dict[str, str]], int]:
    """Parse arXiv Atom XML response into normalized corpus records."""
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    root = ET.fromstring(xml_text)
    total_el = root.find("opensearch:totalResults", ns)
    total_available = (
        int(total_el.text) if total_el is not None and total_el.text else 0
    )

    records: list[dict[str, str]] = []
    for entry in root.findall("atom:entry", ns):
        published = (entry.findtext("atom:published", "", ns) or "").strip()
        year_str = published[:4]
        if not year_str.isdigit() or not (year_start <= int(year_str) <= year_end):
            continue

        raw_id = entry.findtext("atom:id", "", ns) or ""
        arxiv_id = extract_arxiv_id(raw_id)
        title = " ".join((entry.findtext("atom:title", "", ns) or "").split())
        abstract = " ".join((entry.findtext("atom:summary", "", ns) or "").split())

        authors: list[str] = []
        for author in entry.findall("atom:author", ns):
            name = (author.findtext("atom:name", "", ns) or "").strip()
            if name:
                authors.append(name)

        doi_el = entry.find("arxiv:doi", ns)
        doi = normalize_doi(doi_el.text if doi_el is not None else "")
        if not doi and arxiv_id:
            doi = f"10.48550/arxiv.{arxiv_id}"

        cats = [
            cat.attrib.get("term", "")
            for cat in entry.findall("atom:category", ns)
            if cat.attrib.get("term")
        ]
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else ""

        records.append(
            {
                "paper_id": "",
                "track": track,
                "source": "arXiv",
                "title": title,
                "abstract": abstract,
                "authors": "; ".join(authors),
                "year": year_str,
                "journal": "arXiv",
                "doi": doi,
                "arxiv_id": arxiv_id,
                "openalex_id": "",
                "pdf_url": pdf_url,
                "cited_by_count": "0",
                "referenced_works_count": "0",
                "doc_type": "preprint",
                "keywords": "; ".join(cats[:5]),
            }
        )
    return records, total_available


def fetch_arxiv_track(
    session: requests.Session,
    track: str,
    query: str,
    *,
    year_start: int,
    year_end: int,
    max_results: int,
    cache_dir: Path,
) -> tuple[list[dict[str, str]], int]:
    """Fetch matching arXiv preprints politely (3s pause per arXiv API terms)."""
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    xml_text = polite_get_text(
        session,
        ARXIV_API_URL,
        params=params,
        delay=3.0,
        timeout=45,
        cache_dir=cache_dir,
    )
    records, total_available = parse_arxiv_feed(
        xml_text, track, year_start=year_start, year_end=year_end
    )
    print(
        f"[arXiv:{track}] total={total_available}, within {year_start}-{year_end}={len(records)}",
        flush=True,
    )
    return records, total_available


def fetch_scopus_track(
    session: requests.Session,
    track: str,
    query: str,
    *,
    year_start: int,
    year_end: int,
    max_results: int,
    api_key: str,
    cache_dir: Path,
) -> tuple[list[dict[str, str]], int]:
    """Optionally fetch records from Scopus Search API when SCOPUS_API_KEY is set."""
    headers = {"X-ELS-APIKey": api_key, "Accept": "application/json"}
    records: list[dict[str, str]] = []
    total_available = 0
    for year in range(year_start, year_end + 1):
        if len(records) >= max_results:
            break
        q = f"{query} AND PUBYEAR = {year}"
        start = 0
        count = 25
        while len(records) < max_results:
            data = polite_get_json(
                session,
                SCOPUS_SEARCH_URL,
                params={"query": q, "start": start, "count": count, "view": "STANDARD"},
                headers=headers,
                delay=1.0,
                cache_dir=cache_dir,
            )
            sr = data.get("search-results", {})
            year_total = int(sr.get("opensearch:totalResults", 0) or 0)
            if start == 0:
                total_available += year_total
            entries = [e for e in (sr.get("entry") or []) if "error" not in e]
            if not entries:
                break
            for entry in entries:
                doi = normalize_doi(str(entry.get("prism:doi") or ""))
                records.append(
                    {
                        "paper_id": "",
                        "track": track,
                        "source": "Scopus",
                        "title": " ".join(str(entry.get("dc:title") or "").split()),
                        "abstract": str(entry.get("dc:description") or ""),
                        "authors": str(entry.get("dc:creator") or ""),
                        "year": str(entry.get("prism:coverDate") or "")[:4],
                        "journal": str(entry.get("prism:publicationName") or ""),
                        "doi": doi,
                        "arxiv_id": extract_arxiv_id(doi),
                        "openalex_id": "",
                        "pdf_url": "",
                        "cited_by_count": str(entry.get("citedby-count") or 0),
                        "referenced_works_count": "0",
                        "doc_type": str(entry.get("subtypeDescription") or ""),
                        "keywords": str(entry.get("authkeywords") or "").replace(
                            " | ", "; "
                        ),
                    }
                )
            start += count
            if start >= min(year_total, 5000):
                break
    return records[:max_results], total_available


def _merge_field(existing: str, incoming: str) -> str:
    """Merge multi-valued semicolon-separated tags while preserving order."""
    parts = [p.strip() for p in existing.split(";") if p.strip()]
    for item in [p.strip() for p in incoming.split(";") if p.strip()]:
        if item not in parts:
            parts.append(item)
    return "; ".join(parts)


def deduplicate_records(
    records: list[dict[str, str]],
) -> tuple[list[dict[str, str]], int]:
    """Merge duplicate records across tracks and sources deterministically."""
    merged: list[dict[str, str]] = []
    by_openalex: dict[str, int] = {}
    by_doi: dict[str, int] = {}
    by_arxiv: dict[str, int] = {}
    by_norm_title: list[tuple[str, str, int]] = []
    duplicates = 0

    for rec in records:
        oa_id = rec.get("openalex_id", "")
        doi = normalize_doi(rec.get("doi", ""))
        arxiv_id = rec.get("arxiv_id", "") or extract_arxiv_id(doi)
        norm_title = normalize_title(rec.get("title", ""))
        year = rec.get("year", "")

        match_idx: int | None = None
        if oa_id and oa_id in by_openalex:
            match_idx = by_openalex[oa_id]
        elif doi and doi in by_doi:
            match_idx = by_doi[doi]
        elif arxiv_id and arxiv_id in by_arxiv:
            match_idx = by_arxiv[arxiv_id]
        elif norm_title:
            for prev_title, prev_year, idx in by_norm_title:
                ratio = fuzz.token_sort_ratio(prev_title, norm_title)
                if prev_year and year and prev_year != year:
                    year_gap = abs(int(prev_year) - int(year))
                    if not (year_gap <= 1 and ratio >= 98):
                        continue
                if prev_title == norm_title or ratio >= 95:
                    match_idx = idx
                    break

        if match_idx is not None:
            duplicates += 1
            cur = merged[match_idx]
            cur["track"] = _merge_field(cur["track"], rec.get("track", ""))
            cur["source"] = _merge_field(cur["source"], rec.get("source", ""))
            for key in (
                "abstract",
                "authors",
                "journal",
                "doi",
                "arxiv_id",
                "openalex_id",
                "pdf_url",
                "keywords",
                "doc_type",
            ):
                if not cur.get(key) and rec.get(key):
                    cur[key] = rec[key]
            if int(rec.get("cited_by_count") or 0) > int(
                cur.get("cited_by_count") or 0
            ):
                cur["cited_by_count"] = rec["cited_by_count"]
            if int(rec.get("referenced_works_count") or 0) > int(
                cur.get("referenced_works_count") or 0
            ):
                cur["referenced_works_count"] = rec["referenced_works_count"]
        else:
            idx = len(merged)
            item = dict(rec)
            item["doi"] = doi
            item["arxiv_id"] = arxiv_id
            merged.append(item)
            if oa_id:
                by_openalex[oa_id] = idx
            if doi:
                by_doi[doi] = idx
            if arxiv_id:
                by_arxiv[arxiv_id] = idx
            if norm_title:
                by_norm_title.append((norm_title, year, idx))

    for i, item in enumerate(merged, start=1):
        item["paper_id"] = f"P{i:03d}"
    return merged, duplicates


def enrich_missing_openalex_ids(
    session: requests.Session,
    records: list[dict[str, str]],
    *,
    email: str,
    cache_dir: Path,
) -> int:
    """Resolve OpenAlex IDs and reference counts for records lacking openalex_id."""
    resolved = 0
    for rec in records:
        if rec.get("openalex_id"):
            continue
        doi = normalize_doi(rec.get("doi", ""))
        if not doi and rec.get("arxiv_id"):
            doi = f"10.48550/arxiv.{rec['arxiv_id']}"
        if not doi:
            continue

        url = f"{OPENALEX_WORKS_URL}/https://doi.org/{doi}"
        try:
            work = polite_get_json(
                session,
                url,
                params={"mailto": email},
                delay=1.0,
                cache_dir=cache_dir,
            )
        except (requests.RequestException, CrawlRefusalError):
            continue

        if not isinstance(work, dict) or not work.get("id"):
            continue
        parsed = parse_openalex_work(work, rec["track"])
        rec["openalex_id"] = parsed["openalex_id"]
        if not rec["abstract"] and parsed["abstract"]:
            rec["abstract"] = parsed["abstract"]
        if not rec["pdf_url"] and parsed["pdf_url"]:
            rec["pdf_url"] = parsed["pdf_url"]
        if int(parsed["referenced_works_count"]) > int(
            rec.get("referenced_works_count") or 0
        ):
            rec["referenced_works_count"] = parsed["referenced_works_count"]
        if int(parsed["cited_by_count"]) > int(rec.get("cited_by_count") or 0):
            rec["cited_by_count"] = parsed["cited_by_count"]
        resolved += 1
    return resolved


def write_ris(path: Path, records: list[dict[str, str]]) -> None:
    """Export corpus records in standard RIS citation format."""
    lines: list[str] = []
    for rec in records:
        ty = (
            "CONF"
            if re.search(r"conference|proceeding", rec["doc_type"], re.IGNORECASE)
            else "JOUR"
        )
        lines.append(f"TY  - {ty}")
        lines.append(f"TI  - {rec['title']}")
        for author in [a.strip() for a in rec["authors"].split(";") if a.strip()]:
            lines.append(f"AU  - {author}")
        if rec["year"]:
            lines.append(f"PY  - {rec['year']}")
        if rec["journal"]:
            lines.append(f"T2  - {rec['journal']}")
        if rec["abstract"]:
            lines.append(f"AB  - {' '.join(rec['abstract'].split())}")
        for kw in [k.strip() for k in rec["keywords"].split(";") if k.strip()]:
            lines.append(f"KW  - {kw}")
        if rec["doi"]:
            lines.append(f"DO  - {rec['doi']}")
        lines.append(f"DB  - {rec['source']}")
        if rec["openalex_id"]:
            lines.append(f"AN  - {rec['openalex_id']}")
        lines.append("ER  - ")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def _collect_source(
    source_name: str,
    tracks: dict[str, str],
    fetcher: Any,
    *,
    today: str,
    year_start: int,
    year_end: int,
    track_limits: dict[str, int],
    all_records: list[dict[str, str]],
    search_logs: list[dict[str, str]],
) -> None:
    """Execute a source fetcher across all query tracks and append uniform log entries."""
    for track, query in tracks.items():
        try:
            recs, total = fetcher(track, query, track_limits[track])
            all_records.extend(recs)
            status = "ok"
            total_str = str(total)
            fetched_str = str(len(recs))
        except (requests.RequestException, CrawlRefusalError) as exc:
            print(f"[{source_name}:{track}] stopped: {exc}", flush=True)
            status = f"stopped: {exc}"
            total_str = "0"
            fetched_str = "0"
        search_logs.append(
            {
                "database": source_name,
                "track": track,
                "date": today,
                "years": f"{year_start}-{year_end}",
                "total_matched": total_str,
                "fetched": fetched_str,
                "status": status,
            }
        )


def main() -> None:
    """CLI entrypoint for S2ST & MT dual-track literature crawling."""
    parser = argparse.ArgumentParser(description="Crawl S2ST & MT literature politely.")
    parser.add_argument(
        "--sources",
        nargs="+",
        default=["openalex", "arxiv"],
        choices=["openalex", "arxiv", "scopus"],
        help="Sources to query (default: openalex arxiv; scopus requires SCOPUS_API_KEY)",
    )
    parser.add_argument(
        "--max-track1",
        type=int,
        default=80,
        help="Max results per source for Track 1 (S2ST low-resource)",
    )
    parser.add_argument(
        "--max-track2",
        type=int,
        default=50,
        help="Max results per source for Track 2 (Madurese MT/Speech)",
    )
    parser.add_argument(
        "--out-dir",
        default="data/Web-Mining/s2st/slr",
        help="Output directory for metadata CSV/RIS/logs",
    )
    parser.add_argument(
        "--cache-dir",
        default="data/Web-Mining/s2st/cache",
        help="Directory for cached API responses",
    )
    parser.add_argument(
        "--email",
        default=POLITE_EMAIL,
        help="Contact email for OpenAlex polite pool",
    )
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    cache_dir = Path(args.cache_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    all_records: list[dict[str, str]] = []
    search_logs: list[dict[str, str]] = []
    today = dt.datetime.now(tz=dt.UTC).date().isoformat()

    track_limits = {
        "track1_s2st_low_resource": args.max_track1,
        "track2_madurese_mt_speech": args.max_track2,
    }

    if "openalex" in args.sources:
        _collect_source(
            "OpenAlex",
            OPENALEX_TRACKS,
            lambda tr, q, limit: fetch_openalex_track(
                session,
                tr,
                q,
                year_start=YEAR_START,
                year_end=YEAR_END,
                max_results=limit,
                email=args.email,
                cache_dir=cache_dir,
            ),
            today=today,
            year_start=YEAR_START,
            year_end=YEAR_END,
            track_limits=track_limits,
            all_records=all_records,
            search_logs=search_logs,
        )

    if "arxiv" in args.sources:
        _collect_source(
            "arXiv",
            ARXIV_TRACKS,
            lambda tr, q, limit: fetch_arxiv_track(
                session,
                tr,
                q,
                year_start=YEAR_START,
                year_end=YEAR_END,
                max_results=limit,
                cache_dir=cache_dir,
            ),
            today=today,
            year_start=YEAR_START,
            year_end=YEAR_END,
            track_limits=track_limits,
            all_records=all_records,
            search_logs=search_logs,
        )

    if "scopus" in args.sources:
        scopus_key = os.environ.get("SCOPUS_API_KEY", "").strip()
        if not scopus_key:
            print("[Scopus] skipped: SCOPUS_API_KEY not set in environment", flush=True)
            search_logs.append(
                {
                    "database": "Scopus",
                    "track": "all",
                    "date": today,
                    "years": f"{YEAR_START}-{YEAR_END}",
                    "total_matched": "0",
                    "fetched": "0",
                    "status": "skipped_no_api_key",
                }
            )
        else:
            _collect_source(
                "Scopus",
                SCOPUS_TRACKS,
                lambda tr, q, limit: fetch_scopus_track(
                    session,
                    tr,
                    q,
                    year_start=YEAR_START,
                    year_end=YEAR_END,
                    max_results=limit,
                    api_key=scopus_key,
                    cache_dir=cache_dir,
                ),
                today=today,
                year_start=YEAR_START,
                year_end=YEAR_END,
                track_limits=track_limits,
                all_records=all_records,
                search_logs=search_logs,
            )

    unique_records, dup_count = deduplicate_records(all_records)
    resolved_oa = enrich_missing_openalex_ids(
        session, unique_records, email=args.email, cache_dir=cache_dir
    )

    write_csv_rows(out_dir / "papers_corpus.csv", unique_records, CORPUS_FIELDS)
    write_ris(out_dir / "papers_corpus.ris", unique_records)
    write_csv_rows(
        out_dir / "search_log.csv",
        search_logs,
        ["database", "track", "date", "years", "total_matched", "fetched", "status"],
    )
    (out_dir / "queries_used.json").write_text(
        json.dumps(build_query_manifest(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(
        f"Crawl finished: raw={len(all_records)}, unique={len(unique_records)}, "
        f"duplicates_merged={dup_count}, openalex_resolved={resolved_oa}",
        flush=True,
    )


if __name__ == "__main__":
    main()
