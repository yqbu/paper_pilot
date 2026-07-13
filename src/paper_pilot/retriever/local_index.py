from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from paper_pilot.retriever.base import RetrievedChunk, Retriever
from paper_pilot.retriever.file_search import FileSearchRetriever, _chunk_text, _score, _tokenize

INDEX_SCHEMA_VERSION = 1


class LocalSearchIndex:
    def __init__(self, index_dir: str | Path, chunk_size: int = 1200) -> None:
        self.index_dir = Path(index_dir)
        self.chunk_size = chunk_size

    def build(self, text_path: str | Path, arxiv_id: str) -> Path:
        source_path = Path(text_path)
        text = source_path.read_text(encoding="utf-8", errors="ignore")
        chunks = [
            {"index": index, "text": chunk}
            for index, chunk in enumerate(_chunk_text(text, self.chunk_size))
        ]
        payload = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "arxiv_id": arxiv_id,
            "source": str(source_path),
            "chunk_size": self.chunk_size,
            "chunks": chunks,
        }
        output_path = self.index_path(arxiv_id)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def search(self, text_path: str | Path, query: str, limit: int = 5) -> list[RetrievedChunk]:
        index_path = self.index_path_for_text(text_path)
        if not index_path.exists():
            return []
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        source = str(payload.get("source") or Path(text_path))
        query_terms = _tokenize(query)
        chunks = [
            RetrievedChunk(
                text=str(chunk["text"]),
                score=_score(query_terms, str(chunk["text"])),
                source=source,
                index=int(chunk["index"]),
            )
            for chunk in _payload_chunks(payload)
        ]
        ranked = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)
        return ranked[:limit]

    def exists_for_text(self, text_path: str | Path) -> bool:
        return self.index_path_for_text(text_path).exists()

    def index_path(self, arxiv_id: str) -> Path:
        return self.index_dir / f"{_safe_id(arxiv_id)}.json"

    def index_path_for_text(self, text_path: str | Path) -> Path:
        return self.index_dir / f"{Path(text_path).stem}.json"


class IndexedFileSearchRetriever:
    def __init__(self, index: LocalSearchIndex, fallback: Retriever | None = None) -> None:
        self.index = index
        self.fallback = fallback or FileSearchRetriever(chunk_size=index.chunk_size)

    def search(self, path: str | Path, query: str, limit: int = 5) -> list[RetrievedChunk]:
        indexed_chunks = self.index.search(path, query, limit=limit)
        if indexed_chunks or self.index.exists_for_text(path):
            return indexed_chunks
        return self.fallback.search(path, query, limit=limit)


def _payload_chunks(payload: dict[str, Any]) -> list[dict[str, object]]:
    chunks = payload.get("chunks", [])
    if not isinstance(chunks, list):
        return []
    return [chunk for chunk in chunks if isinstance(chunk, dict) and "text" in chunk and "index" in chunk]


def _safe_id(arxiv_id: str) -> str:
    return arxiv_id.replace("/", "_")
