from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

import paper_pilot.cli as cli_module
from paper_pilot.cli import SummarizeBatchResult, app
from paper_pilot.integration.errors import IntegrationExportError
from paper_pilot.integration.exporter import IntegrationExporter
from paper_pilot.integration.lifecycle import refresh_integration_safely
from paper_pilot.papers.store import PaperStore

from conftest import recommendation, sample_paper, write_recommendations

runner = CliRunner()


def write_config(tmp_path: Path) -> tuple[Path, Path]:
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        (
            "storage:\n"
            f'  data_dir: "{data_dir.as_posix()}"\n'
            f'  memory_dir: "{memory_dir.as_posix()}"\n'
        ),
        encoding="utf-8",
    )
    return config_path, data_dir


def test_export_integration_date_rebuilds_without_llm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path, data_dir = write_config(tmp_path)
    write_recommendations(data_dir, "2026-07-02", [recommendation("2607.00001")])
    monkeypatch.setattr(cli_module, "_llm", Mock(side_effect=AssertionError("LLM 不应被调用")))

    result = runner.invoke(
        app,
        ["export-integration", "--config", str(config_path), "--date", "2026-07-02"],
    )

    assert result.exit_code == 0
    assert "Integration Manifest" in result.output
    assert (data_dir / "integration" / "v1" / "daily" / "2026-07-02.json").exists()


def test_export_integration_week_rebuilds_empty_week(tmp_path: Path) -> None:
    config_path, data_dir = write_config(tmp_path)

    result = runner.invoke(
        app,
        ["export-integration", "--config", str(config_path), "--week", "2026-W28"],
    )

    assert result.exit_code == 0
    assert (data_dir / "integration" / "v1" / "weekly" / "2026-W28.json").exists()


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["--date", "2026-07-02", "--week", "2026-W27"],
    ],
)
def test_export_integration_requires_exactly_one_selector(tmp_path: Path, arguments: list[str]) -> None:
    config_path, _ = write_config(tmp_path)

    result = runner.invoke(app, ["export-integration", "--config", str(config_path), *arguments])

    assert result.exit_code == 1
    assert "必须且只能提供一个" in result.output


def test_safe_refresh_logs_integration_failure_without_raising(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(
        IntegrationExporter,
        "export_date",
        Mock(side_effect=IntegrationExportError("boom")),
    )

    refresh_integration_safely(tmp_path, "2026-07-02", "test")

    assert "2026-07-02" in caplog.text
    assert "test" in caplog.text


def test_recommend_refreshes_snapshot_after_persisting_recommendations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path, data_dir = write_config(tmp_path)
    output = data_dir / "recommendations" / "2026-07-02.md"

    def fake_recommend(cfg, date: str) -> Path:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("# Recommendation", encoding="utf-8")
        write_recommendations(data_dir, date, [recommendation("2607.00001")])
        return output

    monkeypatch.setattr(cli_module, "_recommend_for_date", fake_recommend)

    result = runner.invoke(app, ["recommend", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    daily = json.loads(
        (data_dir / "integration" / "v1" / "daily" / "2026-07-02.json").read_text(encoding="utf-8")
    )
    assert daily["stats"]["recommendationCount"] == 1


def test_daily_pipeline_refreshes_snapshot_after_state_sync(tmp_path: Path) -> None:
    config_path, data_dir = write_config(tmp_path)
    write_recommendations(data_dir, "2026-07-02", [recommendation("2607.00001")])

    result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "status"],
    )

    assert result.exit_code == 0
    assert (data_dir / "integration" / "v1" / "daily" / "2026-07-02.json").exists()


def test_review_refreshes_snapshot_after_reading_state_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path, data_dir = write_config(tmp_path)
    PaperStore(data_dir).save_many(
        [sample_paper("2607.00001"), sample_paper("2607.00002")],
        "2026-07-02",
    )
    write_recommendations(
        data_dir,
        "2026-07-02",
        [recommendation("2607.00001", rank=1), recommendation("2607.00002", rank=2)],
    )
    monkeypatch.setattr(
        cli_module,
        "summarize_many",
        Mock(return_value=SummarizeBatchResult(["2607.00001"], [], {})),
    )

    result = runner.invoke(
        app,
        ["review", "--config", str(config_path), "--date", "2026-07-02", "--select", "1", "--yes"],
    )

    assert result.exit_code == 0
    daily_path = data_dir / "integration" / "v1" / "daily" / "2026-07-02.json"
    daily = json.loads(daily_path.read_text(encoding="utf-8"))
    by_id = {item["arxivId"]: item for item in daily["recommendations"]}
    assert by_id["2607.00001"]["readingState"]["summarized"] is True
    assert by_id["2607.00002"]["readingState"]["skipped"] is True


def test_interactive_review_refreshes_feedback_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path, data_dir = write_config(tmp_path)
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "")
    PaperStore(data_dir).save_many([sample_paper("2607.00001")], "2026-07-02")
    write_recommendations(data_dir, "2026-07-02", [recommendation("2607.00001")])
    monkeypatch.setattr(
        cli_module,
        "summarize_many",
        Mock(return_value=SummarizeBatchResult(["2607.00001"], [], {})),
    )
    monkeypatch.setattr(cli_module, "prompt_review_selection", Mock(return_value=["2607.00001"]))
    monkeypatch.setattr(cli_module.typer, "prompt", Mock(return_value="useful evidence"))

    result = runner.invoke(
        app,
        ["review", "--config", str(config_path), "--date", "2026-07-02"],
    )

    assert result.exit_code == 0
    daily_path = data_dir / "integration" / "v1" / "daily" / "2026-07-02.json"
    daily = json.loads(daily_path.read_text(encoding="utf-8"))
    assert daily["recommendations"][0]["readingState"]["feedbackAdded"] is True
