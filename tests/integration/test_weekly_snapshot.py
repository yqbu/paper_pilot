from __future__ import annotations

from pathlib import Path

from paper_pilot.integration.builders import WeeklySnapshotBuilder
from paper_pilot.integration.schema import validate_payload
from paper_pilot.reading_state import ReadingStateStore

from conftest import recommendation, write_recommendations


def test_weekly_builder_deduplicates_equal_rank_by_newest_date(integration_data: Path) -> None:
    write_recommendations(
        integration_data,
        "2026-06-29",
        [recommendation("2607.00001", rank=1, title="Older")],
    )
    write_recommendations(
        integration_data,
        "2026-07-02",
        [recommendation("2607.00001", rank=1, title="Newer")],
    )

    snapshot = WeeklySnapshotBuilder(integration_data).build(
        "2026-W27",
        generated_at="2026-07-13T00:00:00+00:00",
    )

    validate_payload("weekly", snapshot)
    assert snapshot["startDate"] == "2026-06-29"
    assert snapshot["endDate"] == "2026-07-05"
    assert len(snapshot["opportunities"]) == 1
    assert snapshot["opportunities"][0]["title"] == "Newer"
    assert snapshot["opportunities"][0]["sourceRef"]["date"] == "2026-07-02"


def test_weekly_builder_keeps_best_rank_even_when_record_is_older(integration_data: Path) -> None:
    write_recommendations(
        integration_data,
        "2026-06-29",
        [recommendation("2607.00001", rank=1, title="Best")],
    )
    write_recommendations(
        integration_data,
        "2026-07-02",
        [recommendation("2607.00001", rank=2, title="Recent")],
    )

    snapshot = WeeklySnapshotBuilder(integration_data).build("2026-W27")

    assert snapshot["opportunities"][0]["title"] == "Best"
    assert snapshot["opportunities"][0]["rank"] == 1


def test_weekly_builder_returns_schema_valid_empty_week(integration_data: Path) -> None:
    snapshot = WeeklySnapshotBuilder(integration_data).build("2026-W28")

    validate_payload("weekly", snapshot)
    assert snapshot["opportunities"] == []
    assert snapshot["recommendationCount"] == 0
    assert snapshot["availableCount"] == 0


def test_weekly_builder_has_stable_order_and_available_count(integration_data: Path) -> None:
    write_recommendations(
        integration_data,
        "2026-07-02",
        [
            recommendation("2607.00003", rank=2),
            recommendation("2607.00002", rank=1),
            recommendation("2607.00001", rank=1),
        ],
    )
    state_store = ReadingStateStore(integration_data)
    state_store.upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2607.00001", "title": "First"},
            {"arxiv_id": "2607.00002", "title": "Second"},
            {"arxiv_id": "2607.00003", "title": "Third"},
        ],
    )
    state_store.mark_skipped("2026-07-02", ["2607.00002"])

    snapshot = WeeklySnapshotBuilder(integration_data).build("2026-W27")

    assert [item["arxivId"] for item in snapshot["opportunities"]] == [
        "2607.00001",
        "2607.00002",
        "2607.00003",
    ]
    assert snapshot["recommendationCount"] == 3
    assert snapshot["availableCount"] == 2
