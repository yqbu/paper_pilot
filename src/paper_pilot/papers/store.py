from __future__ import annotations

import json
from pathlib import Path

from paper_pilot.papers.models import Paper


class PaperStore:
    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self.items_dir = self.data_dir / "papers" / "items"
        self.dates_dir = self.data_dir / "papers" / "by_date"

    def save_many(self, papers: list[Paper], date: str) -> None:
        self.items_dir.mkdir(parents=True, exist_ok=True)
        self.dates_dir.mkdir(parents=True, exist_ok=True)
        for paper in papers:
            self._paper_path(paper.arxiv_id).write_text(
                json.dumps(paper.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        date_path = self.dates_dir / f"{date}.json"
        existing = self.load_by_date(date) if date_path.exists() else []
        by_id = {paper.arxiv_id: paper for paper in existing}
        by_id.update({paper.arxiv_id: paper for paper in papers})
        ordered = list(by_id.values())
        date_path.write_text(
            json.dumps([paper.to_dict() for paper in ordered], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_by_date(self, date: str) -> list[Paper]:
        path = self.dates_dir / f"{date}.json"
        if not path.exists():
            return []
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [Paper.from_dict(item) for item in raw]

    def get(self, arxiv_id: str) -> Paper | None:
        path = self._paper_path(arxiv_id)
        if not path.exists():
            return None
        return Paper.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def _paper_path(self, arxiv_id: str) -> Path:
        safe_id = arxiv_id.replace("/", "_")
        return self.items_dir / f"{safe_id}.json"
