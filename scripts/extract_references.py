"""Hybrid reference extraction (pypdf + OpenAlex reconciliation) for citation graphs."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import requests
from pypdf import PdfReader
from rapidfuzz import fuzz

from scripts.slr_common import (
    POLITE_EMAIL,
    CrawlRefusalError,
    extract_arxiv_id,
    normalize_doi,
    normalize_title,
    polite_get_json,
    read_csv_rows,
    write_csv_rows,
)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"

_REF_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:\d+\.?\s+)?(?:(?:bibliographical|language\s+resource)\s+references|"
    r"references?|bibliography|works\s+cited|daftar\s+(?:pustaka|kepustakaan))\s*(?:\n|$)",
    re.IGNORECASE,
)
_APPENDIX_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:appendix(?:\s+[a-z0-9]+)?|a\.1\s+[a-z]+|acknowledg?ments?|author biographies)\s*(?:\n|$)",
    re.IGNORECASE,
)
_NUMBERED_SPLIT_RE = re.compile(r"\n(?=[ \t]*(?:\[\d{1,3}\]|\d{1,3}\.)\s+[A-Z])")
_AUTHOR_LINE_START_RE = re.compile(
    r"^(?:[A-Z][A-Za-z'\-\u00c0-\u024f\u00b4]+,\s+[A-Z]|"
    r"[A-Z][A-Za-z.'\-\u00c0-\u024f\u00b4]+(?:\s+[A-Z][A-Za-z.'\-\u00c0-\u024f\u00b4]+){1,4}(?:,|\s+and\s+[A-Z]))"
)
_NON_AUTHOR_PREFIX_RE = re.compile(
    r"^(?:In\s+|Proceedings|Advances|Transactions|Journal|Workshop|Conference|"
    r"International|Association|IEEE|ACM|Springer|Elsevier|arXiv|Pages|Volume)",
    re.IGNORECASE,
)
_PUBLISHER_OR_VENUE_RE = re.compile(
    r"^(?:In\s+Proc|arXiv|https?://|doi:|vol\.|pp\.|Springer|Cambridge\s+University|"
    r"Oxford\s+University|MIT\s+Press|Elsevier|Academic\s+Press|"
    r"Association\s+for\s+Computational\s+Linguistics)",
    re.IGNORECASE,
)
_DOI_RE = re.compile(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[6-9]\d|20[0-2]\d)\b")


def short_openalex_id(raw_id: str | None) -> str:
    """Extract short OpenAlex W-identifier from full URI."""
    if not raw_id:
        return ""
    return raw_id.rstrip("/").rsplit("/", 1)[-1]


def extract_pdf_text(pdf_path: Path, max_pages: int = 120) -> str:
    """Read text from PDF pages with line-wrap de-hyphenation."""
    reader = PdfReader(str(pdf_path))
    pages_text: list[str] = []
    for page in reader.pages[:max_pages]:
        txt = page.extract_text() or ""
        pages_text.append(txt)
    raw_text = "\n".join(pages_text)
    raw_text = re.sub(r"-\s*\n\s*", "", raw_text)
    return raw_text


def isolate_references_section(full_text: str) -> str:
    """Locate the bibliography block inside full PDF text."""
    if not full_text:
        return ""
    search_start = int(len(full_text) * 0.25)
    matches = list(_REF_HEADING_RE.finditer(full_text[search_start:]))
    if not matches:
        return ""

    start_pos = search_start + matches[0].end()
    tail = full_text[start_pos:]
    app_match = _APPENDIX_HEADING_RE.search(tail)
    if app_match and app_match.start() > 200:
        tail = tail[: app_match.start()]
    return tail.strip()


def _parse_reference_fields(raw_entry: str) -> dict[str, str]:
    """Extract DOI, arXiv ID, year, and candidate title fragment from a raw citation."""
    clean_entry = " ".join(raw_entry.split())
    doi_match = _DOI_RE.search(clean_entry)
    doi = normalize_doi(doi_match.group(1)) if doi_match else ""
    arxiv_id = extract_arxiv_id(clean_entry) or extract_arxiv_id(doi)

    years = _YEAR_RE.findall(clean_entry)
    year = years[0] if years else ""

    quoted = re.search(r'["“]([^"”]{15,220})["”]', clean_entry)
    if quoted:
        title_guess = quoted.group(1).strip(" .,")
    else:
        stripped = re.sub(r"^(?:\[\d{1,3}\]|\d{1,3}\.)\s*", "", clean_entry)
        parts = [p.strip() for p in re.split(r"(?<![A-Z])\.\s+", stripped) if p.strip()]
        title_guess = ""
        for part in parts[1:5]:
            if len(part) < 12 or part.isdigit():
                continue
            if not _PUBLISHER_OR_VENUE_RE.match(part):
                title_guess = part
                break
        if not title_guess:
            long_parts = [
                p for p in parts if len(p) >= 12 and not _PUBLISHER_OR_VENUE_RE.match(p)
            ]
            title_guess = long_parts[0] if long_parts else ""

    return {
        "raw_reference": clean_entry[:600],
        "doi": doi,
        "arxiv_id": arxiv_id,
        "year": year,
        "title_guess": title_guess[:240],
    }


def split_reference_entries(ref_block: str) -> list[dict[str, str]]:
    """Split a bibliography block into individual structured reference items."""
    if not ref_block:
        return []

    is_numbered = bool(
        re.search(r"(?:^|\n)\s*(?:\[1\]|1\.)\s+", ref_block.strip())
        and re.search(r"(?:^|\n)\s*(?:\[2\]|2\.)\s+", ref_block.strip())
    )
    chunks = _NUMBERED_SPLIT_RE.split("\n" + ref_block.strip()) if is_numbered else []
    entries = [c.strip() for c in chunks if len(" ".join(c.split())) >= 25]

    if not is_numbered or len(entries) < 4:
        # Unnumbered ACL/APA/LREC style: stitch lines until author-line boundary
        lines = [ln.strip() for ln in ref_block.splitlines() if ln.strip()]
        stitched: list[str] = []
        buf: list[str] = []
        for ln in lines:
            if _REF_HEADING_RE.match(f"\n{ln}\n"):
                continue
            buf_text = " ".join(buf)
            prev_ends_entry = bool(buf and re.search(r"[.)\d]\s*$", buf[-1]))
            starts_author = bool(
                _AUTHOR_LINE_START_RE.match(ln) and not _NON_AUTHOR_PREFIX_RE.match(ln)
            )
            if (
                buf
                and prev_ends_entry
                and starts_author
                and (_YEAR_RE.search(buf_text) or len(buf_text) > 100)
            ):
                stitched.append(buf_text)
                buf = [ln]
            else:
                buf.append(ln)
        if buf:
            stitched.append(" ".join(buf))
        if len(stitched) >= len(entries):
            entries = [s for s in stitched if len(s) >= 25]

    parsed: list[dict[str, str]] = []
    for idx, entry in enumerate(entries, start=1):
        fields = _parse_reference_fields(entry)
        fields["ref_index"] = str(idx)
        parsed.append(fields)
    return parsed


def fetch_openalex_work_references(
    session: requests.Session,
    openalex_ids: list[str],
    *,
    email: str,
    cache_dir: Path,
) -> tuple[dict[str, list[str]], dict[str, dict[str, str]]]:
    """Fetch referenced_works for corpus papers and batch-resolve cited target metadata."""
    paper_to_refs: dict[str, list[str]] = {}
    all_target_ids: list[str] = []
    seen_targets: set[str] = set()

    # Batch fetch corpus works (50 per request) to retrieve referenced_works arrays
    valid_ids = [oid for oid in openalex_ids if oid]
    for i in range(0, len(valid_ids), 50):
        batch = valid_ids[i : i + 50]
        filter_expr = "openalex:" + "|".join(batch)
        data = polite_get_json(
            session,
            OPENALEX_WORKS_URL,
            params={
                "filter": filter_expr,
                "per-page": 50,
                "select": "id,referenced_works",
                "mailto": email,
            },
            delay=1.0,
            cache_dir=cache_dir,
        )
        for work in data.get("results") or []:
            src_id = short_openalex_id(str(work.get("id") or ""))
            refs = [
                short_openalex_id(r) for r in (work.get("referenced_works") or []) if r
            ]
            paper_to_refs[src_id] = refs
            for target_id in refs:
                if target_id not in seen_targets:
                    seen_targets.add(target_id)
                    all_target_ids.append(target_id)

    # Batch resolve metadata only for referenced works cited >= 1 time
    target_meta: dict[str, dict[str, str]] = {}
    for i in range(0, len(all_target_ids), 50):
        batch = all_target_ids[i : i + 50]
        filter_expr = "openalex:" + "|".join(batch)
        try:
            data = polite_get_json(
                session,
                OPENALEX_WORKS_URL,
                params={
                    "filter": filter_expr,
                    "per-page": 50,
                    "select": "id,doi,title,display_name,publication_year,primary_location,ids,authorships",
                    "mailto": email,
                },
                delay=1.0,
                cache_dir=cache_dir,
            )
        except (requests.RequestException, CrawlRefusalError) as exc:
            print(f"[OpenAlex batch target resolve] stopped: {exc}", flush=True)
            break

        for work in data.get("results") or []:
            wid = short_openalex_id(str(work.get("id") or ""))
            doi = normalize_doi(str(work.get("doi") or ""))
            ids = work.get("ids") or {}
            arxiv_id = extract_arxiv_id(str(ids.get("arxiv") or doi))
            prim = work.get("primary_location") or {}
            venue = str(((prim.get("source") or {}).get("display_name")) or "")
            if not venue and arxiv_id:
                venue = "arXiv"
            auths = work.get("authorships") or []
            first_author = ""
            if auths:
                first_author = str(
                    ((auths[0] or {}).get("author") or {}).get("display_name") or ""
                )
            title = " ".join(
                str(work.get("title") or work.get("display_name") or "").split()
            )
            target_meta[wid] = {
                "target_id": wid,
                "target_title": title,
                "target_year": str(work.get("publication_year") or ""),
                "target_doi": doi,
                "target_arxiv_id": arxiv_id,
                "target_venue": venue,
                "target_first_author": first_author,
            }

    return paper_to_refs, target_meta


def match_pdf_ref_to_canonical(
    pdf_ref: dict[str, str],
    candidate_targets: list[dict[str, str]],
) -> dict[str, str] | None:
    """Match a parsed PDF reference entry to a canonical target work."""
    pdf_doi = pdf_ref.get("doi", "")
    pdf_arxiv = pdf_ref.get("arxiv_id", "")
    pdf_year = pdf_ref.get("year", "")
    norm_raw = normalize_title(pdf_ref.get("raw_reference", ""))
    norm_guess = normalize_title(pdf_ref.get("title_guess", ""))

    for cand in candidate_targets:
        if pdf_doi and cand.get("target_doi") == pdf_doi:
            return cand
        if pdf_arxiv and cand.get("target_arxiv_id") == pdf_arxiv:
            return cand

    best_cand: dict[str, str] | None = None
    best_score = 0.0
    for cand in candidate_targets:
        c_title = normalize_title(cand.get("target_title", ""))
        if len(c_title) < 16:
            continue
        c_year = cand.get("target_year", "")
        if pdf_year and c_year and abs(int(pdf_year) - int(c_year)) > 1:
            continue
        score = fuzz.partial_ratio(c_title, norm_raw) if norm_raw else 0.0
        if norm_guess:
            score = max(score, fuzz.token_sort_ratio(c_title, norm_guess))
        if score >= 88.0 and score > best_score:
            best_score = score
            best_cand = cand
    return best_cand


def _make_pdf_canonical_id(
    pdf_ref: dict[str, str], pool: list[dict[str, str]]
) -> dict[str, str]:
    """Deduplicate unmatched PDF-only references across papers into shared canonical nodes."""
    doi = pdf_ref.get("doi", "")
    arxiv_id = pdf_ref.get("arxiv_id", "")
    title = pdf_ref.get("title_guess", "") or pdf_ref.get("raw_reference", "")[:120]
    year = pdf_ref.get("year", "")
    norm_t = normalize_title(title)

    for existing in pool:
        if doi and existing.get("target_doi") == doi:
            return existing
        if arxiv_id and existing.get("target_arxiv_id") == arxiv_id:
            return existing
        ex_norm = normalize_title(existing.get("target_title", ""))
        if norm_t and ex_norm and len(norm_t) >= 16:
            ex_year = existing.get("target_year", "")
            if year and ex_year and year != ex_year:
                continue
            if fuzz.token_sort_ratio(norm_t, ex_norm) >= 88.0:
                return existing

    seed = doi or (f"arxiv:{arxiv_id}" if arxiv_id else f"{norm_t}|{year}")
    canon_id = "PDFREF_" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
    node = {
        "target_id": canon_id,
        "target_title": title,
        "target_year": year,
        "target_doi": doi,
        "target_arxiv_id": arxiv_id,
        "target_venue": "arXiv" if arxiv_id else "",
        "target_first_author": "",
    }
    pool.append(node)
    return node


def reconcile_references(
    corpus_rows: list[dict[str, str]],
    pdf_refs_by_paper: dict[str, list[dict[str, str]]],
    paper_to_oa_refs: dict[str, list[str]],
    oa_target_meta: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    """Merge PDF-parsed and OpenAlex references into deduplicated canonical edges."""
    global_oa_pool = list(oa_target_meta.values())
    seen_pool_ids = {m["target_id"] for m in global_oa_pool}
    for crow in corpus_rows:
        cid = (crow.get("openalex_id") or "").strip() or crow["paper_id"]
        if cid in seen_pool_ids:
            continue
        seen_pool_ids.add(cid)
        global_oa_pool.append(
            {
                "target_id": cid,
                "target_title": crow.get("title", ""),
                "target_year": crow.get("year", ""),
                "target_doi": normalize_doi(crow.get("doi", "")),
                "target_arxiv_id": crow.get("arxiv_id", ""),
                "target_venue": crow.get("journal", ""),
                "target_first_author": "",
            }
        )

    unmatched_pdf_pool: list[dict[str, str]] = []
    normalized_edges: list[dict[str, str]] = []

    for row in corpus_rows:
        paper_id = row["paper_id"]
        oa_id = row.get("openalex_id", "")
        oa_ref_ids = paper_to_oa_refs.get(oa_id, [])
        local_candidates = [
            oa_target_meta[rid] for rid in oa_ref_ids if rid in oa_target_meta
        ]

        matched_oa_ids: set[str] = set()
        seen_targets_for_paper: set[str] = set()

        for pdf_ref in pdf_refs_by_paper.get(paper_id, []):
            match = match_pdf_ref_to_canonical(pdf_ref, local_candidates)
            if match is None:
                match = match_pdf_ref_to_canonical(pdf_ref, global_oa_pool)

            if match is not None:
                tid = match["target_id"]
                matched_oa_ids.add(tid)
                source_tag = "pdf+openalex"
                node_meta = match
            else:
                node_meta = _make_pdf_canonical_id(pdf_ref, unmatched_pdf_pool)
                tid = node_meta["target_id"]
                source_tag = "pdf"

            if tid in (oa_id, paper_id) or tid in seen_targets_for_paper:
                continue
            seen_targets_for_paper.add(tid)
            normalized_edges.append(
                {
                    "source_paper_id": paper_id,
                    "source_openalex_id": oa_id,
                    "source_title": row.get("title", ""),
                    "source_year": row.get("year", ""),
                    "target_id": tid,
                    "target_title": node_meta["target_title"],
                    "target_year": node_meta["target_year"],
                    "target_doi": node_meta["target_doi"],
                    "target_arxiv_id": node_meta["target_arxiv_id"],
                    "target_venue": node_meta["target_venue"],
                    "extraction_method": source_tag,
                }
            )

        for tid in oa_ref_ids:
            if tid in matched_oa_ids or tid == oa_id or tid in seen_targets_for_paper:
                continue
            meta = oa_target_meta.get(tid)
            if not meta:
                continue
            seen_targets_for_paper.add(tid)
            normalized_edges.append(
                {
                    "source_paper_id": paper_id,
                    "source_openalex_id": oa_id,
                    "source_title": row.get("title", ""),
                    "source_year": row.get("year", ""),
                    "target_id": tid,
                    "target_title": meta["target_title"],
                    "target_year": meta["target_year"],
                    "target_doi": meta["target_doi"],
                    "target_arxiv_id": meta["target_arxiv_id"],
                    "target_venue": meta["target_venue"],
                    "extraction_method": "openalex",
                }
            )

    return normalized_edges


def main() -> None:
    """CLI entrypoint for hybrid PDF + OpenAlex reference extraction."""
    parser = argparse.ArgumentParser(
        description="Extract and normalize paper references."
    )
    parser.add_argument(
        "--corpus",
        default="data/Web-Mining/s2st/slr/papers_corpus.csv",
        help="Path to crawled papers_corpus.csv",
    )
    parser.add_argument(
        "--manifest",
        default="data/Web-Mining/s2st/pdf_manifest.csv",
        help="Path to pdf_manifest.csv produced by download_papers.py",
    )
    parser.add_argument(
        "--out-dir",
        default="data/Web-Mining/s2st/citations",
        help="Output directory for raw PDF and normalized reference CSVs",
    )
    parser.add_argument(
        "--cache-dir",
        default="data/Web-Mining/s2st/cache",
        help="Cache directory for OpenAlex reference lookups",
    )
    parser.add_argument(
        "--email",
        default=POLITE_EMAIL,
        help="Polite pool email for OpenAlex API",
    )
    parser.add_argument(
        "--skip-api",
        action="store_true",
        help="Disable OpenAlex reference lookup (PDF extraction only)",
    )
    args = parser.parse_args()

    corpus_path = Path(args.corpus)
    if not corpus_path.exists():
        sys.exit(f"Corpus CSV not found: {corpus_path}")
    corpus_rows = read_csv_rows(corpus_path)

    manifest_by_id: dict[str, str] = {}
    manifest_path = Path(args.manifest)
    if manifest_path.exists():
        for row in read_csv_rows(manifest_path):
            if row.get("pdf_path"):
                manifest_by_id[row["paper_id"]] = row["pdf_path"]

    raw_pdf_rows: list[dict[str, str]] = []
    pdf_refs_by_paper: dict[str, list[dict[str, str]]] = {}

    for row in corpus_rows:
        pid = row["paper_id"]
        pdf_str = manifest_by_id.get(pid, "")
        if not pdf_str:
            continue
        pdf_path = Path(pdf_str)
        if not pdf_path.exists():
            continue
        try:
            full_text = extract_pdf_text(pdf_path)
            ref_block = isolate_references_section(full_text)
            parsed_refs = split_reference_entries(ref_block)
        except Exception as exc:  # noqa: BLE001 - isolate malformed PDFs per paper
            print(f"[PDF:{pid}] failed parsing {pdf_path.name}: {exc}", flush=True)
            continue

        pdf_refs_by_paper[pid] = parsed_refs
        for item in parsed_refs:
            raw_pdf_rows.append(
                {
                    "paper_id": pid,
                    "paper_title": row.get("title", ""),
                    "pdf_file": pdf_path.name,
                    "ref_index": item["ref_index"],
                    "year": item["year"],
                    "doi": item["doi"],
                    "arxiv_id": item["arxiv_id"],
                    "title_guess": item["title_guess"],
                    "raw_reference": item["raw_reference"],
                }
            )
        print(
            f"[PDF:{pid}] extracted {len(parsed_refs)} references from {pdf_path.name}",
            flush=True,
        )

    paper_to_oa_refs: dict[str, list[str]] = {}
    oa_target_meta: dict[str, dict[str, str]] = {}
    if not args.skip_api:
        session = requests.Session()
        oa_ids = [
            row.get("openalex_id", "") for row in corpus_rows if row.get("openalex_id")
        ]
        paper_to_oa_refs, oa_target_meta = fetch_openalex_work_references(
            session,
            oa_ids,
            email=args.email,
            cache_dir=Path(args.cache_dir),
        )

    normalized_edges = reconcile_references(
        corpus_rows, pdf_refs_by_paper, paper_to_oa_refs, oa_target_meta
    )

    out_dir = Path(args.out_dir)
    write_csv_rows(
        out_dir / "references_raw_pdf.csv",
        raw_pdf_rows,
        [
            "paper_id",
            "paper_title",
            "pdf_file",
            "ref_index",
            "year",
            "doi",
            "arxiv_id",
            "title_guess",
            "raw_reference",
        ],
    )
    write_csv_rows(
        out_dir / "references_normalized.csv",
        normalized_edges,
        [
            "source_paper_id",
            "source_openalex_id",
            "source_title",
            "source_year",
            "target_id",
            "target_title",
            "target_year",
            "target_doi",
            "target_arxiv_id",
            "target_venue",
            "extraction_method",
        ],
    )
    print(
        f"Extraction finished: pdf_papers={len(pdf_refs_by_paper)}, "
        f"raw_pdf_refs={len(raw_pdf_rows)}, normalized_edges={len(normalized_edges)}, "
        f"oa_targets={len(oa_target_meta)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
