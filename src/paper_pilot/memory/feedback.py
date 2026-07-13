from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class FeedbackEntry:
    timestamp: str
    arxiv_id: str
    note: str


class FeedbackStore:
    def __init__(self, memory_dir: str | Path) -> None:
        self.memory_dir = Path(memory_dir)
        self.path = self.memory_dir / "feedback_log.md"

    def append(self, arxiv_id: str, note: str, timestamp: str | None = None) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        actual_timestamp = timestamp or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        entry = f"\n## {actual_timestamp}\n\n- arXiv ID: {arxiv_id}\n- 反馈: {note}\n"
        if not self.path.exists():
            self.path.write_text("# 反馈记录\n", encoding="utf-8")
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(entry)

    def load(self, limit: int | None = None) -> list[FeedbackEntry]:
        if not self.path.exists():
            return []
        entries = _parse_feedback_log(self.path.read_text(encoding="utf-8"))
        if limit is not None:
            return entries[-limit:]
        return entries


def _parse_feedback_log(content: str) -> list[FeedbackEntry]:
    entries: list[FeedbackEntry] = []
    current_timestamp = ""
    current_arxiv_id = ""
    current_note = ""
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            if current_timestamp and current_arxiv_id and current_note:
                entries.append(FeedbackEntry(current_timestamp, current_arxiv_id, current_note))
            current_timestamp = line.removeprefix("## ").strip()
            current_arxiv_id = ""
            current_note = ""
            continue
        if line.startswith("- arXiv ID:"):
            current_arxiv_id = line.split(":", 1)[1].strip()
            continue
        if line.startswith("- 反馈:"):
            current_note = line.split(":", 1)[1].strip()
    if current_timestamp and current_arxiv_id and current_note:
        entries.append(FeedbackEntry(current_timestamp, current_arxiv_id, current_note))
    return entries
