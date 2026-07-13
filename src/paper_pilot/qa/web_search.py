from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import quote_plus

import httpx


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str

    def to_prompt_line(self) -> str:
        return f"- {self.title}: {self.snippet}\n  {self.url}"


def search_web(query: str, limit: int = 5) -> list[SearchResult]:
    url = f"https://duckduckgo.com/html/?q={quote_plus(query)}"
    response = httpx.get(url, timeout=20.0, follow_redirects=True)
    response.raise_for_status()
    return _parse_duckduckgo_html(response.text)[:limit]


def _parse_duckduckgo_html(html: str) -> list[SearchResult]:
    pattern = re.compile(
        r'<a rel="nofollow" class="result__a" href="(?P<url>[^"]+)">(?P<title>.*?)</a>.*?'
        r'<a class="result__snippet".*?>(?P<snippet>.*?)</a>',
        re.DOTALL,
    )
    results: list[SearchResult] = []
    for match in pattern.finditer(html):
        title = _strip_tags(unescape(match.group("title")))
        snippet = _strip_tags(unescape(match.group("snippet")))
        results.append(SearchResult(title=title, url=unescape(match.group("url")), snippet=snippet))
    return results


def _strip_tags(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<.*?>", "", value)).strip()
