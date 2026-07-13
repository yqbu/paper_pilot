from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class Paper:
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    arxiv_url: str
    pdf_url: str
    source_email_id: str
    ingested_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Paper":
        return cls(
            arxiv_id=str(data["arxiv_id"]),
            title=str(data["title"]),
            authors=[str(author) for author in data.get("authors", [])],
            abstract=str(data["abstract"]),
            arxiv_url=str(data["arxiv_url"]),
            pdf_url=str(data["pdf_url"]),
            source_email_id=str(data.get("source_email_id", "")),
            ingested_at=str(data.get("ingested_at", "")),
        )
