from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from paper_pilot.papers.models import Paper


@pytest.fixture
def integration_data(tmp_path: Path) -> Path:
    return tmp_path / "data"


def recommendation(
    arxiv_id: str,
    *,
    rank: int = 1,
    title: str = "Recommendation title",
    level: str = "high",
    reason: str = "Relevant evidence",
    preference_rationale: str | None = "Matches preferences",
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "rank": rank,
        "arxiv_id": arxiv_id,
        "title": title,
        "recommendation_level": level,
        "reason": reason,
    }
    if preference_rationale is not None:
        item["preference_rationale"] = preference_rationale
    return item


def write_recommendations(data_dir: Path, date: str, items: list[dict[str, Any]]) -> Path:
    path = data_dir / "recommendations" / f"{date}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"date": date, "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def sample_paper(arxiv_id: str, title: str = "Stored paper") -> Paper:
    return Paper(
        arxiv_id=arxiv_id,
        title=title,
        authors=["Alice", "Bob"],
        abstract="Private abstract",
        arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
        source_email_id="mail-1",
        ingested_at="2026-07-02T08:00:00+00:00",
    )
