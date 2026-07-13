from pathlib import Path

from paper_pilot.memory.feedback import FeedbackStore
from paper_pilot.memory.preference import PreferenceMemory
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore


def test_paper_store_saves_and_loads_by_date(tmp_path: Path) -> None:
    store = PaperStore(tmp_path / "data")
    paper = Paper(
        arxiv_id="2501.01234",
        title="Agent Memory",
        authors=["Alice"],
        abstract="A paper about memory.",
        arxiv_url="https://arxiv.org/abs/2501.01234",
        pdf_url="https://arxiv.org/pdf/2501.01234",
        source_email_id="sample",
        ingested_at="2026-07-01T08:00:00+08:00",
    )

    store.save_many([paper], date="2026-07-01")

    assert store.load_by_date("2026-07-01") == [paper]
    assert store.get("2501.01234") == paper


def test_preference_memory_initializes_and_updates(tmp_path: Path) -> None:
    memory = PreferenceMemory(tmp_path / "memory")

    path = memory.ensure_exists()
    memory.write("# 阅读偏好\n\n- 喜欢 Agent 论文.\n")

    assert path.name == "preference.md"
    assert "Agent" in memory.read()


def test_feedback_store_appends_markdown_entry(tmp_path: Path) -> None:
    feedback = FeedbackStore(tmp_path / "memory")

    feedback.append("2501.01234", "喜欢系统实现", timestamp="2026-07-01T09:00:00+08:00")

    content = (tmp_path / "memory" / "feedback_log.md").read_text(encoding="utf-8")
    assert "2501.01234" in content
    assert "喜欢系统实现" in content
