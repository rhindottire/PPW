"""Shared utilities for polite SLR crawling, caching, normalization, and CSV I/O."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests

POLITE_EMAIL = "230411100197@student.trunojoyo.ac.id"
POLITE_USER_AGENT = f"PPW-S2ST-CitationBot/1.0 (mailto:{POLITE_EMAIL})"

_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_ARXIV_NEW_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arxiv\.|arxiv:\s*)(\d{4}\.\d{4,5})(?:v\d+)?",
    re.IGNORECASE,
)
_ARXIV_OLD_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arxiv\.|arxiv:\s*)([a-z\-]+/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)
_ARXIV_BARE_RE = re.compile(r"^(\d{4}\.\d{4,5})(?:v\d+)?$")


class CrawlRefusalError(RuntimeError):
    """Raised immediately when an upstream host refuses access (HTTP 403 or 429)."""

    def __init__(self, status_code: int, url: str, detail: str = "") -> None:
        self.status_code = status_code
        self.url = url
        msg = f"Upstream refused request (HTTP {status_code}) at {url}"
        if detail:
            msg = f"{msg}: {detail[:200]}"
        super().__init__(msg)


def normalize_doi(doi: str | None) -> str:
    """Return lowercase bare DOI string (10.xxxx/yyyy) without URL prefixes."""
    if not doi:
        return ""
    cleaned = _DOI_PREFIX_RE.sub("", doi.strip().lower())
    return cleaned.strip(" .,;)>\"'")


def extract_arxiv_id(value: str | None) -> str:
    """Extract a canonical versionless arXiv identifier from a URL, DOI, or string."""
    if not value:
        return ""
    text = value.strip()
    for pattern in (_ARXIV_NEW_RE, _ARXIV_OLD_RE, _ARXIV_BARE_RE):
        match = pattern.search(text)
        if match:
            return match.group(1).lower()
    return ""


def normalize_title(title: str | None) -> str:
    """Normalize a paper title into space-separated lowercase ASCII alphanumeric tokens."""
    if not title:
        return ""
    ascii_text = (
        unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    )
    tokens = re.findall(r"[a-z0-9]+", ascii_text.lower())
    return " ".join(tokens)


def sanitize_filename(name: str, max_length: int = 80) -> str:
    """Sanitize a string into a safe filesystem filename fragment."""
    cleaned = re.sub(r'[\\/*?:"<>|]', "", name)
    cleaned = re.sub(r"\s+", "_", cleaned.strip())
    return cleaned[:max_length] or "paper"


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Reconstruct readable abstract prose from OpenAlex's inverted word index."""
    if not inverted_index:
        return ""
    max_pos = max(
        (pos for positions in inverted_index.values() for pos in positions), default=-1
    )
    if max_pos < 0:
        return ""
    words = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            if 0 <= pos <= max_pos:
                words[pos] = word
    return " ".join(w for w in words if w).strip()


def cache_get(cache_dir: Path | None, key: str) -> Any | None:
    """Read cached JSON payload for key if present."""
    if cache_dir is None:
        return None
    path = cache_dir / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def cache_put(cache_dir: Path | None, key: str, data: Any) -> None:
    """Persist JSON payload to cache_dir keyed by SHA-256 of key."""
    if cache_dir is None:
        return
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def polite_get_text(
    session: requests.Session,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    delay: float = 1.0,
    timeout: int = 30,
    cache_dir: Path | None = None,
    cache_key: str | None = None,
) -> str:
    """Fetch text/XML politely with >= 1s delay, cache reuse, and 403/429 stop."""
    effective_key = cache_key or f"{url}|{json.dumps(params or {}, sort_keys=True)}"
    cached = cache_get(cache_dir, effective_key)
    if isinstance(cached, dict) and isinstance(cached.get("text"), str):
        return cached["text"]

    req_headers = {"User-Agent": POLITE_USER_AGENT}
    if headers:
        req_headers.update(headers)

    wait_seconds = max(1.0, delay)
    for attempt in range(3):
        resp = session.get(url, params=params, headers=req_headers, timeout=timeout)
        if resp.status_code in (403, 429):
            raise CrawlRefusalError(resp.status_code, resp.url, resp.text)
        if resp.status_code in (500, 502, 503, 504) and attempt < 2:
            time.sleep(wait_seconds * (attempt + 1))
            continue
        resp.raise_for_status()
        time.sleep(wait_seconds)
        text = resp.text
        cache_put(cache_dir, effective_key, {"text": text})
        return text

    raise RuntimeError(f"Failed to fetch text from {url} after retries")


def polite_get_json(
    session: requests.Session,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    delay: float = 1.0,
    timeout: int = 30,
    cache_dir: Path | None = None,
    cache_key: str | None = None,
) -> Any:
    """Fetch JSON politely with >= 1s delay, cache reuse, and immediate stop on 403/429."""
    effective_key = cache_key or f"{url}|{json.dumps(params or {}, sort_keys=True)}"
    cached = cache_get(cache_dir, effective_key)
    if cached is not None:
        return cached

    req_headers = {"User-Agent": POLITE_USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    wait_seconds = max(1.0, delay)
    for attempt in range(3):
        resp = session.get(url, params=params, headers=req_headers, timeout=timeout)
        if resp.status_code in (403, 429):
            raise CrawlRefusalError(resp.status_code, resp.url, resp.text)
        if resp.status_code in (500, 502, 503, 504) and attempt < 2:
            time.sleep(wait_seconds * (attempt + 1))
            continue
        resp.raise_for_status()
        time.sleep(wait_seconds)
        data = resp.json()
        cache_put(cache_dir, effective_key, data)
        return data

    raise RuntimeError(f"Failed to fetch JSON from {url} after retries")


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read CSV file into a list of string dictionaries using UTF-8-SIG."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv_rows(
    path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str],
) -> None:
    """Write dictionaries to CSV with UTF-8-SIG encoding for clean Excel compatibility."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
