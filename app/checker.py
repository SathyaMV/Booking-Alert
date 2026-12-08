"""Scrapes District movie pages and finds which watched theatres have shows listed."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

CONFIG_PATH = Path(os.getenv("THEATRES_FILE", Path(__file__).with_name("theatres.json")))

# Text after these markers is SEO footer / FAQ, which lists every cinema in the city
# and would cause false positives. We cut the page text at the first one found.
FOOTER_MARKERS = [
    "frequently asked",
    "explore by chain",
    "book tickets for the latest",
    "find the best cinemas",
    "plan ahead for the most awaited",
    "discover movies in",
    "download the app",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-IN,en;q=0.9",
}

# Optional extra dates to look at, e.g. "2026-12-17,2026-12-18".
# District shows the first bookable date by default; extra dates are fetched
# with ?<DATE_PARAM>=<date>. If District ignores the param it's just a duplicate fetch.
EXTRA_DATES = [d.strip() for d in os.getenv("EXTRA_DATES", "").split(",") if d.strip()]
DATE_PARAM = os.getenv("DATE_PARAM", "fromdate")


@dataclass
class Theatre:
    id: str
    name: str
    pages: list[str]
    include_all: list[str]
    include_any: list[str]
    exclude: list[str]

    def matches(self, line: str) -> bool:
        l = line.lower()
        has = lambda w: re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", l) is not None
        if not all(has(w) for w in self.include_all):
            return False
        if self.include_any and not any(has(w) for w in self.include_any):
            return False
        return not any(has(w) for w in self.exclude)


def load_config() -> tuple[dict[str, str], list[Theatre]]:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return cfg["pages"], [Theatre(**t) for t in cfg["theatres"]]


def listing_lines(html: str) -> list[str]:
    """Return text lines from the showtimes area only (no nav, footer, FAQ)."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "footer", "nav", "header"]):
        tag.decompose()
    root = soup.find("main") or soup.body or soup
    lines = [ln.strip() for ln in root.get_text("\n").splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        if any(m in ln.lower() for m in FOOTER_MARKERS):
            return lines[:i]
    return lines


def find_theatres(html: str, theatres: list[Theatre]) -> dict[str, str]:
    """Map theatre id -> matched line for every watched theatre listed on the page."""
    found: dict[str, str] = {}
    for line in listing_lines(html):
        if len(line) > 200:  # cinema names are short; skip paragraphs
            continue
        for t in theatres:
            if t.id not in found and t.matches(line):
                found[t.id] = line
    return found


def page_urls(base: str) -> list[str]:
    sep = "&" if "?" in base else "?"
    return [base] + [f"{base}{sep}{DATE_PARAM}={d}" for d in EXTRA_DATES]


async def check_all(client: httpx.AsyncClient) -> tuple[dict[str, dict], list[str]]:
    """Returns ({theatre_id: {"name", "line", "url"}}, [errors])."""
    pages, theatres = load_config()
    results: dict[str, dict] = {}
    errors: list[str] = []
    for key, base in pages.items():
        watched = [t for t in theatres if key in t.pages]
        if not watched:
            continue
        for url in page_urls(base):
            try:
                r = await client.get(url, headers=HEADERS, timeout=20, follow_redirects=True)
                if r.status_code != 200:
                    errors.append(f"{url} -> HTTP {r.status_code}")
                    continue
            except httpx.HTTPError as e:
                errors.append(f"{url} -> {type(e).__name__}: {e}")
                continue
            for tid, line in find_theatres(r.text, watched).items():
                t = next(t for t in theatres if t.id == tid)
                results.setdefault(tid, {"name": t.name, "line": line, "url": base})
    return results, errors
