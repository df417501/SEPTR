"""Search adapters for digital identity discovery."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, unquote, urlparse

import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SearchResult:
    """A single web search result candidate."""

    title: str
    url: str
    snippet: str = ""
    rank: int = 0


class SearchClient(Protocol):
    """Provider-agnostic search interface."""

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        """Return ordered search results for a query."""


class MockSearchClient:
    """Deterministic search client for tests and offline MVP demos."""

    def __init__(self, fixtures: dict[str, list[SearchResult]] | None = None) -> None:
        """Create a mock client.

        Args:
            fixtures: Optional mapping of query substring → results.
        """

        self.fixtures = fixtures or {}

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        """Return fixture results matching the query."""

        lowered = query.lower()
        for key, results in self.fixtures.items():
            if key.lower() in lowered:
                return list(results[:limit])
        return []


class DuckDuckGoSearchClient:
    """DuckDuckGo HTML search client (no API key required).

    Used for MVP identity discovery. Results are best-effort and may change;
    scoring/filtering remain the source of correctness.
    """

    def __init__(self, *, timeout_seconds: float = 20.0) -> None:
        """Initialize the HTTP search client."""

        self.timeout_seconds = timeout_seconds

    def search(self, query: str, *, limit: int = 10) -> list[SearchResult]:
        """Search DuckDuckGo HTML endpoint and parse result links."""

        logger.info("DuckDuckGo search query=%r limit=%s", query, limit)
        try:
            with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
                response = client.post(
                    "https://html.duckduckgo.com/html/",
                    data={"q": query},
                    headers={"User-Agent": "SEPTR-Identity/1.0"},
                )
                response.raise_for_status()
                html = response.text
        except Exception as exc:  # noqa: BLE001
            logger.exception("DuckDuckGo search failed: %s", exc)
            return []

        return _parse_duckduckgo_html(html, limit=limit)


def _parse_duckduckgo_html(html: str, *, limit: int) -> list[SearchResult]:
    """Parse DuckDuckGo HTML result page into SearchResult rows."""

    results: list[SearchResult] = []
    # DuckDuckGo result links often look like:
    # <a rel="nofollow" class="result__a" href="...">Title</a>
    pattern = re.compile(
        r'class="result__a"[^>]*href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    snippet_pattern = re.compile(
        r'class="result__snippet"[^>]*>(?P<snippet>.*?)</(?:a|td|div)>',
        re.IGNORECASE | re.DOTALL,
    )
    snippets = [
        re.sub(r"<[^>]+>", "", match.group("snippet")).strip()
        for match in snippet_pattern.finditer(html)
    ]

    for index, match in enumerate(pattern.finditer(html)):
        if index >= limit:
            break
        href = _unwrap_ddg_url(match.group("href"))
        title = re.sub(r"<[^>]+>", "", match.group("title")).strip()
        snippet = snippets[index] if index < len(snippets) else ""
        if not href:
            continue
        results.append(SearchResult(title=title, url=href, snippet=snippet, rank=index + 1))
    logger.debug("Parsed %s DuckDuckGo results", len(results))
    return results


def _unwrap_ddg_url(href: str) -> str:
    """Extract the destination URL from a DuckDuckGo redirect link."""

    href = unquote(href)
    parsed = urlparse(href)
    if "duckduckgo.com" in (parsed.netloc or "") and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(qs["uddg"][0])
    if href.startswith("//"):
        return "https:" + href
    return href
