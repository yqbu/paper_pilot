from __future__ import annotations

import re
from pathlib import Path

from paper_pilot.retriever.base import RetrievedChunk

WORD_PATTERN = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fff]+")


class FileSearchRetriever:
    def __init__(self, chunk_size: int = 1200) -> None:
        self.chunk_size = chunk_size

    def search(self, path: str | Path, query: str, limit: int = 5) -> list[RetrievedChunk]:
        source_path = Path(path)
        if not source_path.exists():
            return []
        text = source_path.read_text(encoding="utf-8", errors="ignore")
        query_terms = _tokenize(query)
        chunks = [
            RetrievedChunk(text=chunk, score=_score(query_terms, chunk), source=str(source_path), index=index)
            for index, chunk in enumerate(_chunk_text(text, self.chunk_size))
        ]
        ranked = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)
        return ranked[:limit]


def _chunk_text(text: str, chunk_size: int) -> list[str]:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", text) if paragraph.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
        if len(paragraph) <= chunk_size:
            current = paragraph
        else:
            chunks.extend(paragraph[start : start + chunk_size] for start in range(0, len(paragraph), chunk_size))
            current = ""
    if current:
        chunks.append(current)
    return chunks or ([text[:chunk_size]] if text else [])


def _score(query_terms: set[str], text: str) -> float:
    if not query_terms:
        return 0.0
    text_terms = _tokenize(text)
    overlap = query_terms & text_terms
    return len(overlap) / len(query_terms)


def _tokenize(value: str) -> set[str]:
    return {match.group(0).lower() for match in WORD_PATTERN.finditer(value)}
