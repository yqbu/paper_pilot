from __future__ import annotations

from pathlib import Path

from paper_pilot.integration.builders import DailySnapshotBuilder
from paper_pilot.integration.schema import validate_payload
from paper_pilot.papers.store import PaperStore
from paper_pilot.reading_state import ReadingStateStore

from conftest import recommendation, sample_paper, write_recommendations


def test_daily_builder_exports_missing_paper_with_stable_sort_and_stats(integration_data: Path) -> None:
    write_recommendations(
        integration_data,
        "2026-07-02",
        [
            recommendation("2607.00002", rank=2, title="Second"),
            recommendation("arXiv:2607.00001v2", rank=1, title="First"),
        ],
    )
    state_store = ReadingStateStore(integration_data)
    state_store.upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2607.00001", "title": "First"},
            {"arxiv_id": "2607.00002", "title": "Second"},
        ],
    )
    state_store.mark_summarized("2026-07-02", ["2607.00002"])

    snapshot = DailySnapshotBuilder(integration_data).build(
        "2026-07-02",
        generated_at="2026-07-13T00:00:00+00:00",
    )

    validate_payload("daily", snapshot)
    assert [item["arxivId"] for item in snapshot["recommendations"]] == ["2607.00001", "2607.00002"]
    assert snapshot["recommendations"][0]["authors"] == []
    assert snapshot["recommendations"][0]["arxivUrl"] == "https://arxiv.org/abs/2607.00001"
    assert snapshot["stats"] == {
        "recommendationCount": 2,
        "availableCount": 1,
        "summarizedCount": 1,
        "skippedCount": 0,
    }


def test_daily_builder_uses_paper_details_without_leaking_private_fields(integration_data: Path) -> None:
    PaperStore(integration_data).save_many([sample_paper("2607.00001")], "2026-07-02")
    write_recommendations(integration_data, "2026-07-02", [recommendation("2607.00001")])

    item = DailySnapshotBuilder(integration_data).build("2026-07-02")["recommendations"][0]

    assert item["title"] == "Stored paper"
    assert item["authors"] == ["Alice", "Bob"]
    assert "abstract" not in item
    assert "source_email_id" not in item
    assert "ingested_at" not in item


def test_available_ignores_selected_and_feedback_but_excludes_skipped(integration_data: Path) -> None:
    write_recommendations(integration_data, "2026-07-02", [recommendation("2607.00001")])
    state_store = ReadingStateStore(integration_data)
    state_store.upsert_recommended("2026-07-02", [{"arxiv_id": "2607.00001", "title": "First"}])
    state_store.mark_selected("2026-07-02", ["2607.00001"])
    state_store.mark_feedback_added("2026-07-02", ["2607.00001"])

    available = DailySnapshotBuilder(integration_data).build("2026-07-02")
    state_store.mark_skipped("2026-07-02", ["2607.00001"])
    skipped = DailySnapshotBuilder(integration_data).build("2026-07-02")

    assert available["stats"]["availableCount"] == 1
    assert skipped["stats"]["availableCount"] == 0
    assert skipped["stats"]["skippedCount"] == 1


def test_daily_content_hash_is_stable_when_only_generated_at_changes(integration_data: Path) -> None:
    write_recommendations(integration_data, "2026-07-02", [recommendation("2607.00001")])
    builder = DailySnapshotBuilder(integration_data)

    first = builder.build("2026-07-02", generated_at="2026-07-13T00:00:00+00:00")
    second = builder.build("2026-07-02", generated_at="2026-07-14T00:00:00+00:00")

    assert first["meta"]["contentHash"] == second["meta"]["contentHash"]
    assert first["meta"]["revision"] == second["meta"]["revision"]
    assert first["meta"]["generatedAt"] != second["meta"]["generatedAt"]
