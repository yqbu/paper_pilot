from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Callable

import pytest

from paper_pilot.integration.atomic import AtomicJsonWriter
from paper_pilot.integration.errors import IntegrationExportError
from paper_pilot.integration.exporter import IntegrationExporter
from paper_pilot.integration.schema import validate_payload
from paper_pilot.reading_state import ReadingStateStore

from conftest import recommendation, write_recommendations


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def prepare_recommendation(data_dir: Path) -> None:
    write_recommendations(data_dir, "2026-07-02", [recommendation("2607.00001")])
    ReadingStateStore(data_dir).upsert_recommended(
        "2026-07-02",
        [{"arxiv_id": "2607.00001", "title": "First"}],
    )


def test_exporter_creates_schema_valid_manifest_and_stable_instance_id(integration_data: Path) -> None:
    prepare_recommendation(integration_data)
    exporter = IntegrationExporter(integration_data)

    first = exporter.export_date("2026-07-02")
    second = exporter.export_date("2026-07-02")
    first_manifest = load_json(first.manifest_path)
    second_manifest = load_json(second.manifest_path)

    validate_payload("manifest", second_manifest)
    assert uuid.UUID(first_manifest["instanceId"]).version == 4
    assert second_manifest["instanceId"] == first_manifest["instanceId"]
    assert second_manifest["contentHash"] == first_manifest["contentHash"]
    assert second_manifest["revision"] == first_manifest["revision"]
    assert second_manifest["latestDailyDate"] == "2026-07-02"
    assert second_manifest["latestWeeklyPeriod"] == "2026-W27"


def test_instance_id_survives_data_directory_move(integration_data: Path, tmp_path: Path) -> None:
    prepare_recommendation(integration_data)
    original = IntegrationExporter(integration_data).export_date("2026-07-02")
    original_id = load_json(original.manifest_path)["instanceId"]
    moved = tmp_path / "moved-data"
    shutil.copytree(integration_data, moved)

    moved_result = IntegrationExporter(moved).export_date("2026-07-02")

    assert load_json(moved_result.manifest_path)["instanceId"] == original_id


@pytest.mark.parametrize(
    "state_method",
    ["mark_selected", "mark_summarized", "mark_skipped", "mark_feedback_added"],
)
def test_reading_state_change_updates_daily_weekly_and_manifest_revisions(
    integration_data: Path,
    state_method: str,
) -> None:
    prepare_recommendation(integration_data)
    exporter = IntegrationExporter(integration_data)
    first = exporter.export_date("2026-07-02")
    first_daily = load_json(first.daily_path)["meta"]["revision"]
    first_weekly = load_json(first.weekly_path)["meta"]["revision"]
    first_manifest = load_json(first.manifest_path)["revision"]

    getattr(ReadingStateStore(integration_data), state_method)("2026-07-02", ["2607.00001"])
    second = exporter.export_date("2026-07-02")

    assert load_json(second.daily_path)["meta"]["revision"] != first_daily
    assert load_json(second.weekly_path)["meta"]["revision"] != first_weekly
    assert load_json(second.manifest_path)["revision"] != first_manifest


def test_exporter_writes_manifest_last(integration_data: Path) -> None:
    prepare_recommendation(integration_data)
    calls: list[str] = []

    class RecordingWriter(AtomicJsonWriter):
        def write(
            self,
            target: str | Path,
            payload: dict[str, Any],
            validator: Callable[[dict[str, Any]], None],
        ) -> Path:
            calls.append(Path(target).name)
            return super().write(target, payload, validator)

    IntegrationExporter(integration_data, writer=RecordingWriter()).export_date("2026-07-02")

    assert calls == ["2026-07-02.json", "2026-W27.json", "manifest.json"]


def test_export_failure_preserves_previous_snapshot(integration_data: Path) -> None:
    prepare_recommendation(integration_data)
    initial = IntegrationExporter(integration_data).export_date("2026-07-02")
    old_daily = initial.daily_path.read_bytes()

    class FailingWriter(AtomicJsonWriter):
        def write(
            self,
            target: str | Path,
            payload: dict[str, Any],
            validator: Callable[[dict[str, Any]], None],
        ) -> Path:
            if Path(target).name == "2026-07-02.json":
                raise OSError("disk unavailable")
            return super().write(target, payload, validator)

    with pytest.raises(IntegrationExportError, match="disk unavailable"):
        IntegrationExporter(integration_data, writer=FailingWriter()).export_date("2026-07-02")

    assert initial.daily_path.read_bytes() == old_daily


def test_export_week_builds_empty_week_without_daily_snapshot(integration_data: Path) -> None:
    result = IntegrationExporter(integration_data).export_week("2026-W28")

    assert result.daily_path is None
    assert result.weekly_path is not None
    assert load_json(result.weekly_path)["opportunities"] == []
    assert load_json(result.manifest_path)["latestDailyDate"] is None


def test_manifest_rejects_snapshot_with_stale_content_hash(integration_data: Path) -> None:
    prepare_recommendation(integration_data)
    result = IntegrationExporter(integration_data).export_date("2026-07-02")
    daily = load_json(result.daily_path)
    daily["recommendations"][0]["title"] = "Tampered"
    result.daily_path.write_text(json.dumps(daily, ensure_ascii=False, indent=2), encoding="utf-8")

    with pytest.raises(IntegrationExportError, match="contentHash 不匹配"):
        IntegrationExporter(integration_data).export_week("2026-W28")


def test_exporter_rejects_manifest_with_stale_content_hash(integration_data: Path) -> None:
    prepare_recommendation(integration_data)
    result = IntegrationExporter(integration_data).export_date("2026-07-02")
    manifest = load_json(result.manifest_path)
    manifest["instanceId"] = str(uuid.uuid4())
    result.manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    with pytest.raises(IntegrationExportError, match="contentHash 不匹配"):
        IntegrationExporter(integration_data).export_week("2026-W28")
