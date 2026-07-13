from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ReadingStateItem:
    arxiv_id: str
    title: str
    recommended: bool = False
    selected: bool = False
    summarized: bool = False
    skipped: bool = False
    feedback_added: bool = False
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReadingStateItem":
        return cls(
            arxiv_id=str(data["arxiv_id"]),
            title=str(data.get("title", "")),
            recommended=bool(data.get("recommended", False)),
            selected=bool(data.get("selected", False)),
            summarized=bool(data.get("summarized", False)),
            skipped=bool(data.get("skipped", False)),
            feedback_added=bool(data.get("feedback_added", False)),
            updated_at=str(data.get("updated_at", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReadingStateStore:
    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self.state_dir = self.data_dir / "reading_state"

    def load(self, date: str) -> dict[str, ReadingStateItem]:
        path = self._path(date)
        if not path.exists():
            return {}
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("items", raw if isinstance(raw, list) else [])
        return {str(item["arxiv_id"]): ReadingStateItem.from_dict(item) for item in items}

    def save(self, date: str, items: dict[str, ReadingStateItem]) -> Path:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        path = self._path(date)
        ordered = sorted(items.values(), key=lambda item: item.arxiv_id)
        path.write_text(
            json.dumps(
                {"date": date, "items": [item.to_dict() for item in ordered]},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return path

    def upsert_recommended(self, date: str, recommendations: list[dict[str, Any]]) -> Path:
        items = self.load(date)
        now = _now()
        for recommendation in recommendations:
            arxiv_id = str(recommendation["arxiv_id"])
            existing = items.get(arxiv_id)
            items[arxiv_id] = ReadingStateItem(
                arxiv_id=arxiv_id,
                title=str(recommendation.get("title", existing.title if existing else "")),
                recommended=True,
                selected=existing.selected if existing else False,
                summarized=existing.summarized if existing else False,
                skipped=existing.skipped if existing else False,
                feedback_added=existing.feedback_added if existing else False,
                updated_at=now,
            )
        return self.save(date, items)

    def mark_selected(self, date: str, arxiv_ids: list[str]) -> Path:
        return self._mark(date, arxiv_ids, selected=True, skipped=False)

    def mark_summarized(self, date: str, arxiv_ids: list[str]) -> Path:
        return self._mark(date, arxiv_ids, summarized=True)

    def mark_skipped(self, date: str, arxiv_ids: list[str]) -> Path:
        return self._mark(date, arxiv_ids, skipped=True)

    def mark_feedback_added(self, date: str, arxiv_ids: list[str]) -> Path:
        return self._mark(date, arxiv_ids, feedback_added=True)

    def _mark(self, date: str, arxiv_ids: list[str], **updates: bool) -> Path:
        items = self.load(date)
        now = _now()
        for arxiv_id in arxiv_ids:
            existing = items.get(arxiv_id)
            if existing is None:
                existing = ReadingStateItem(arxiv_id=arxiv_id, title="")
            data = existing.to_dict()
            data.update(updates)
            data["updated_at"] = now
            items[arxiv_id] = ReadingStateItem.from_dict(data)
        return self.save(date, items)

    def _path(self, date: str) -> Path:
        return self.state_dir / f"{date}.json"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
