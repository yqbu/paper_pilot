from pathlib import Path

from paper_pilot.reading_state import ReadingStateStore


def test_reading_state_store_marks_selected_and_summarized(tmp_path: Path) -> None:
    store = ReadingStateStore(tmp_path / "data")

    store.upsert_recommended(
        "2026-07-01",
        [
            {"arxiv_id": "2501.01234", "title": "Agent Memory Systems"},
            {"arxiv_id": "2501.05678", "title": "Retrieval Agents"},
        ],
    )
    store.mark_selected("2026-07-01", ["2501.01234"])
    store.mark_summarized("2026-07-01", ["2501.01234"])
    state = store.load("2026-07-01")

    first = state["2501.01234"]
    second = state["2501.05678"]
    assert first.arxiv_id == "2501.01234"
    assert first.title == "Agent Memory Systems"
    assert first.recommended is True
    assert first.selected is True
    assert first.summarized is True
    assert first.skipped is False
    assert first.feedback_added is False
    assert first.updated_at
    assert second.selected is False


def test_reading_state_store_persists_json_by_date(tmp_path: Path) -> None:
    store = ReadingStateStore(tmp_path / "data")

    store.upsert_recommended("2026-07-01", [{"arxiv_id": "2501.01234", "title": "Agent Memory Systems"}])
    reloaded = ReadingStateStore(tmp_path / "data").load("2026-07-01")

    assert "2501.01234" in reloaded
    assert (tmp_path / "data" / "reading_state" / "2026-07-01.json").exists()
