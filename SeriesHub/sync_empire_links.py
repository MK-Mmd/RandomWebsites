"""
sync_empire_links.py — Rate-limit-aware EmpireBestTV direct-link resolver for SeriesHub.

Reads lists.json next to this script, queries the configured EmpireBestTV mirror's
search page (with gzip compression) for any show not yet cached in empire_links.json,
parses Nuxt 3's embedded __NUXT_DATA__ SSR payload (with an HTML <a> fallback), and
stores ONLY relative paths (e.g. "/series/breaking-bad") so changing the mirror domain
in SeriesHub automatically updates every card link.

Zero external dependencies (Python 3.9+ standard library only).

Usage:
    python sync_empire_links.py
    python sync_empire_links.py --workers 2 --delay 0.6 --base-url https://ebtvmovie38.cfd
    python sync_empire_links.py --refresh
"""

from __future__ import annotations

import argparse
import concurrent.futures
import difflib
import gzip
import html as html_lib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_BASE_URL = os.environ.get("EMPIRE_BASE_URL", "https://ebtvmovie38.cfd")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


@dataclass
class Candidate:
    path: str
    title: str
    year: Optional[int]
    media_type: str  # "serial" | "movie" | "unknown"


def parse_entry(raw: str) -> Tuple[str, Optional[int]]:
    """Strip optional TVmaze @id and (YYYY) suffix from a SeriesHub title."""
    title = raw.strip()
    title = re.sub(r"\s*@\d+\s*$", "", title).strip()
    year: Optional[int] = None
    m = re.search(r"\((\d{4})\)\s*$", title)
    if m:
        year = int(m.group(1))
        title = title[: m.start()].strip()
    return title, year


def normalize_text(s: str) -> str:
    s = html_lib.unescape(s).lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def slug_to_text(path: str) -> str:
    slug = path.rstrip("/").rsplit("/", 1)[-1]
    return normalize_text(slug.replace("-", " "))


def fetch_html(url: str, timeout: float = 15.0, retries: int = 4) -> Optional[str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,fa;q=0.8",
            "Accept-Encoding": "gzip",
        },
    )
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                try:
                    wait_s = float(retry_after) if retry_after else 3.0 * (attempt + 1)
                except ValueError:
                    wait_s = 3.0 * (attempt + 1)
                time.sleep(min(wait_s, 15.0))
                continue
            print(f"  [HTTP {e.code}] {url}", file=sys.stderr)
            return None
        except Exception as e:
            if attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            print(f"  [ERR] {url}: {e}", file=sys.stderr)
            return None
    return None


def _deref(payload: List[Any], value: Any) -> Any:
    """Dereference a single Nuxt 3 devalue integer index into the payload table."""
    if isinstance(value, int) and not isinstance(value, bool):
        if 0 <= value < len(payload):
            return payload[value]
    return value


def extract_nuxt_candidates(page_html: str) -> List[Candidate]:
    """
    Parse Nuxt 3's <script id="__NUXT_DATA__" type="application/json"> payload
    and extract media items (slug, title, year, type).
    """
    m = re.search(
        r'<script\b[^>]*\bid=["\']__NUXT_DATA__["\'][^>]*>(.*?)</script>',
        page_html,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []

    try:
        payload = json.loads(m.group(1))
    except json.JSONDecodeError:
        return []

    if not isinstance(payload, list):
        return []

    candidates: Dict[str, Candidate] = {}

    for entry in payload:
        if not isinstance(entry, dict) or "slug" not in entry:
            continue

        slug = _deref(payload, entry.get("slug"))
        if not isinstance(slug, str):
            continue
        slug = slug.strip().strip("/")
        if not slug or "/" in slug or not re.match(r"^[a-z0-9][a-z0-9\-_]*$", slug, re.I):
            continue

        raw_type = ""
        for type_key in ("type", "search_type", "media_type", "post_type"):
            if type_key in entry:
                val = _deref(payload, entry[type_key])
                if isinstance(val, str) and val.strip():
                    raw_type = val.strip().lower()
                    break

        if raw_type in ("serial", "series", "tv", "show"):
            media_type = "serial"
            path = f"/series/{slug}"
        elif raw_type in ("movie", "movies", "film"):
            media_type = "movie"
            path = f"/movies/{slug}"
        else:
            if not any(
                k in entry
                for k in ("has_subtitles", "has_dubbing", "imdb_rate", "imdb", "release_year", "year")
            ):
                continue
            media_type = "unknown"
            path = f"/series/{slug}"

        title = ""
        for title_key in ("en_title", "title", "name", "original_title", "english_title"):
            if title_key in entry:
                val = _deref(payload, entry[title_key])
                if isinstance(val, str) and val.strip():
                    title = val.strip()
                    break

        year: Optional[int] = None
        for year_key in ("year", "release_year", "published_year", "release_date"):
            if year_key in entry:
                val = _deref(payload, entry[year_key])
                if isinstance(val, (int, str)):
                    ym = re.search(r"\b((?:19|20)\d{2})\b", str(val))
                    if ym:
                        year = int(ym.group(1))
                        break
        if year is None and title:
            ym = re.search(r"\b((?:19|20)\d{2})\b", title)
            if ym:
                year = int(ym.group(1))

        if path not in candidates:
            candidates[path] = Candidate(
                path=path,
                title=title or slug.replace("-", " "),
                year=year,
                media_type=media_type,
            )

    return list(candidates.values())


def extract_html_candidates(page_html: str) -> List[Candidate]:
    """Fallback HTML extractor for <a href="/series/..."> or <a href="/movies/..."> links."""
    pattern = re.compile(
        r'<a\b[^>]*href=["\'](?:https?://[^"\']+)?(/(?:series|movies)/[^"\'?#]+)["\'][^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    seen: Dict[str, Candidate] = {}
    for match in pattern.finditer(page_html):
        path = match.group(1).rstrip("/")
        raw_inner = re.sub(r"<[^>]+>", " ", match.group(2))
        text = re.sub(r"\s+", " ", html_lib.unescape(raw_inner)).strip()
        ym = re.search(r"\b((?:19|20)\d{2})\b", f"{path} {text}")
        year = int(ym.group(1)) if ym else None
        media_type = "serial" if path.startswith("/series/") else "movie"
        if path not in seen or len(text) > len(seen[path].title):
            seen[path] = Candidate(path=path, title=text, year=year, media_type=media_type)
    return list(seen.values())


def extract_candidates(page_html: str) -> List[Candidate]:
    nuxt_items = extract_nuxt_candidates(page_html)
    if nuxt_items:
        return nuxt_items
    return extract_html_candidates(page_html)


def score_candidate(
    cand: Candidate, target_title: str, target_year: Optional[int]
) -> float:
    norm_target = normalize_text(target_title)
    norm_slug = slug_to_text(cand.path)
    norm_title = normalize_text(cand.title)

    slug_no_year = re.sub(r"\b(19|20)\d{2}\b", "", norm_slug).strip()
    title_no_year = re.sub(r"\b(19|20)\d{2}\b", "", norm_title).strip()

    sim_slug = difflib.SequenceMatcher(None, norm_target, slug_no_year).ratio()
    sim_title = (
        difflib.SequenceMatcher(None, norm_target, title_no_year).ratio()
        if title_no_year
        else 0.0
    )
    score = max(sim_slug, sim_title)

    if norm_target == slug_no_year or norm_target == title_no_year:
        score += 0.15

    if cand.media_type == "serial" or cand.path.startswith("/series/"):
        score += 0.10
    elif cand.media_type == "movie" or cand.path.startswith("/movies/"):
        score -= 0.05

    if target_year is not None and cand.year is not None:
        if cand.year == target_year:
            score += 0.15
        elif abs(cand.year - target_year) == 1:
            score += 0.02
        else:
            score -= 0.25

    return score


def resolve_title(
    base_url: str, raw_title: str, min_score: float = 0.84, debug: bool = False
) -> Optional[str]:
    title, year = parse_entry(raw_title)
    query = urllib.parse.urlencode({"q": title, "page": "1"})
    search_url = f"{base_url.rstrip('/')}/search?{query}"

    candidates: List[Candidate] = []
    # Retry once with backoff if server returned a soft-throttled page with 0 results
    for soft_attempt in range(2):
        page_html = fetch_html(search_url)
        if not page_html:
            return None
        candidates = extract_candidates(page_html)
        if candidates:
            break
        if soft_attempt == 0:
            time.sleep(3.5)

    if not candidates:
        return None

    best_cand: Optional[Candidate] = None
    best_score = -1.0
    for cand in candidates:
        sc = score_candidate(cand, title, year)
        if debug:
            print(f"    cand: {cand.path} | {cand.title!r} ({cand.year}) -> {sc:.2f}")
        if sc > best_score:
            best_score = sc
            best_cand = cand

    if best_cand and best_score >= min_score:
        return best_cand.path
    return None


def save_output(output_path: Path, data: Dict[str, str]) -> None:
    sorted_out = {k: data[k] for k in sorted(data.keys(), key=str.lower)}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(sorted_out, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rate-limit-aware EmpireBestTV direct-link resolver for SeriesHub."
    )
    parser.add_argument(
        "--lists",
        type=Path,
        default=SCRIPT_DIR / "lists.json",
        help="Path to lists.json (default: next to this script)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=SCRIPT_DIR / "empire_links.json",
        help="Path to empire_links.json (default: next to this script)",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Active EmpireBestTV mirror URL (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=2,
        help="Number of concurrent search workers (default: 2 to avoid burst rate limits)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.6,
        help="Per-worker delay in seconds between requests (default: 0.6)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-check all titles even if already present in empire_links.json",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Print candidate scoring details for each title",
    )
    args = parser.parse_args()

    if not args.lists.exists():
        print(f"Error: {args.lists} not found.", file=sys.stderr)
        return 1

    lists_data = json.loads(args.lists.read_text(encoding="utf-8"))
    unique_titles: List[str] = []
    seen = set()
    for items in lists_data.values():
        if isinstance(items, list):
            for raw in items:
                clean = str(raw).strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    unique_titles.append(clean)

    existing: Dict[str, str] = {}
    if args.output.exists() and not args.refresh:
        try:
            loaded = json.loads(args.output.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = {
                    str(k).strip(): str(v).strip()
                    for k, v in loaded.items()
                    if isinstance(v, str) and v.strip()
                }
        except Exception as e:
            print(f"Warning: could not parse existing {args.output}: {e}", file=sys.stderr)

    updated = dict(existing)
    to_fetch = (
        unique_titles
        if args.refresh
        else [t for t in unique_titles if t not in updated]
    )
    skipped = len(unique_titles) - len(to_fetch)

    if not to_fetch:
        print(f"All {len(unique_titles)} titles are already cached in {args.output}.")
        return 0

    print(
        f"Resolving {len(to_fetch)} titles ({skipped} cached) with {args.workers} workers..."
    )
    t0 = time.monotonic()
    matched = 0
    fallback = 0
    done_count = 0
    lock = threading.Lock()

    def worker(raw_title: str) -> Tuple[str, Optional[str]]:
        path = resolve_title(args.base_url, raw_title, debug=args.debug)
        if args.delay > 0:
            time.sleep(args.delay)
        return raw_title, path

    try:
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=max(1, args.workers)
        ) as executor:
            futures = [executor.submit(worker, t) for t in to_fetch]
            for fut in concurrent.futures.as_completed(futures):
                raw_title, path = fut.result()
                with lock:
                    done_count += 1
                    if path:
                        updated[raw_title] = path
                        matched += 1
                        print(f"[{done_count}/{len(to_fetch)}] [MATCH] {raw_title} -> {path}")
                    else:
                        fallback += 1
                        print(f"[{done_count}/{len(to_fetch)}] [SEARCH FALLBACK] {raw_title}")
    except KeyboardInterrupt:
        print("\nInterrupted! Saving partial progress...", file=sys.stderr)
        save_output(args.output, updated)
        return 130

    save_output(args.output, updated)
    elapsed = time.monotonic() - t0
    print(
        f"\nDone in {elapsed:.1f}s: {matched} new matches, {skipped} cached, "
        f"{fallback} will use search fallback."
    )
    print(f"Saved {len(updated)} direct links to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())