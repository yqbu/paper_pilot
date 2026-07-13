from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    score: float
    source: str
    index: int


class Retriever(Protocol):
    def search(self, path: str | Path, query: str, limit: int = 5) -> list[RetrievedChunk]:
        ...
