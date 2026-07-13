from pathlib import Path

import pytest
from typer.testing import CliRunner

import paper_pilot.cli as cli_module
from paper_pilot.cli import (
    SummarizeBatchResult,
    SummarizeDependencies,
    app,
    parse_review_selection,
    summarize_many,
)
from paper_pilot.config import AppConfig, EmailConfig, FeatureConfig, LLMConfig, StorageConfig
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore
from paper_pilot.reading_state import ReadingStateStore


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        self.calls.append((system_prompt, user_prompt))
        return "Summary body."


runner = CliRunner()


def _config(tmp_path: Path) -> AppConfig:
    return AppConfig(
        llm=LLMConfig(base_url="https://example.test", model="test-model", api_key="test-key", extra_body={}),
        email=EmailConfig(
            imap_host="imap.example.test",
            imap_port=993,
            username="",
            password="",
            mailbox="INBOX",
            arxiv_sender_hint="arxiv",
        ),
        storage=StorageConfig(data_dir=tmp_path / "data", memory_dir=tmp_path / "memory"),
        features=FeatureConfig(web_search=False),
    )


def _paper(arxiv_id: str, title: str) -> Paper:
    return Paper(
        arxiv_id=arxiv_id,
        title=title,
        authors=["Alice"],
        abstract=f"Abstract for {title}.",
        arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
        source_email_id="sample",
        ingested_at="2026-07-01T08:00:00+08:00",
    )


def test_summarize_many_skips_existing_summary_without_force(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    store = PaperStore(cfg.storage.data_dir)
    store.save_many([_paper("2501.01234", "Agent Memory Systems")], "2026-07-01")
    summary_path = cfg.storage.data_dir / "summaries" / "2501.01234.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")
    llm = FakeLLM()

    result = summarize_many(
        cfg,
        ["2501.01234"],
        force=False,
        deps=SummarizeDependencies(
            llm=llm,
            download_pdf=lambda url, path: Path(path),
            extract_pdf_text=lambda pdf, text: "Extracted text.",
        ),
    )

    assert result.succeeded == []
    assert result.skipped == ["2501.01234"]
    assert result.failed == {}
    assert llm.calls == []


def test_summarize_many_continues_when_one_paper_fails(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    store = PaperStore(cfg.storage.data_dir)
    store.save_many(
        [
            _paper("2501.01234", "Agent Memory Systems"),
            _paper("2501.05678", "Retrieval Agents"),
        ],
        "2026-07-01",
    )

    def download_pdf(url: str, path: str | Path) -> Path:
        if "2501.01234" in url:
            raise RuntimeError("download failed")
        return Path(path)

    result = summarize_many(
        cfg,
        ["2501.01234", "2501.05678"],
        force=False,
        deps=SummarizeDependencies(
            llm=FakeLLM(),
            download_pdf=download_pdf,
            extract_pdf_text=lambda pdf, text: "Extracted text.",
        ),
    )

    assert result.succeeded == ["2501.05678"]
    assert "2501.01234" in result.failed
    assert (cfg.storage.data_dir / "summaries" / "2501.05678.md").exists()


def test_summarize_many_reports_pdf_download_context(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    store = PaperStore(cfg.storage.data_dir)
    store.save_many([_paper("2501.01234", "Agent Memory Systems")], "2026-07-02")

    def download_pdf(url: str, path: str | Path) -> Path:
        raise RuntimeError("network down")

    result = summarize_many(
        cfg,
        ["2501.01234"],
        force=False,
        deps=SummarizeDependencies(
            llm=FakeLLM(),
            download_pdf=download_pdf,
            extract_pdf_text=lambda pdf, text: "Extracted text.",
        ),
    )

    message = result.failed["2501.01234"]
    assert "2501.01234" in message
    assert "https://arxiv.org/pdf/2501.01234" in message
    assert "paper-pilot summarize 2501.01234 --force" in message


def test_parse_review_selection_accepts_numbers_and_arxiv_ids() -> None:
    items = [
        {"arxiv_id": "2501.01234", "title": "Agent Memory Systems"},
        {"arxiv_id": "2501.05678", "title": "Retrieval Agents"},
        {"arxiv_id": "2501.09999", "title": "Preference Learning"},
    ]

    selected = parse_review_selection("1, 3, 2501.05678", items)

    assert selected == ["2501.01234", "2501.09999", "2501.05678"]


def test_parse_review_selection_accepts_recommendation_levels() -> None:
    items = [
        {"arxiv_id": "2501.01234", "title": "Agent Memory Systems", "recommendation_level": "high"},
        {"arxiv_id": "2501.05678", "title": "Retrieval Agents", "recommendation_level": "medium"},
        {"arxiv_id": "2501.09999", "title": "Preference Learning", "recommendation_level": "high"},
    ]

    selected = parse_review_selection("high, 2", items)

    assert selected == ["2501.01234", "2501.09999", "2501.05678"]


def test_parse_review_selection_rejects_unknown_token() -> None:
    with pytest.raises(ValueError, match="9"):
        parse_review_selection("9", [{"arxiv_id": "2501.01234", "title": "Agent Memory Systems"}])


def test_review_reprompts_after_invalid_selection(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many([_paper("2501.01234", "Agent Memory Systems")], "2026-07-02")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.json").write_text(
        """
{
  "date": "2026-07-02",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2501.01234",
      "title": "Agent Memory Systems",
      "recommendation_level": "high",
      "reason": "Matches preference."
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["review", "--config", str(config_path), "--date", "2026-07-02"],
        input="9\n\n",
    )

    assert result.exit_code == 0
    assert "选择无效" in result.output
    assert "未选择论文, review 结束." in result.output


def test_review_accepts_recommendation_level_selection(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many(
        [
            _paper("2501.01234", "Agent Memory Systems"),
            _paper("2501.05678", "Retrieval Agents"),
        ],
        "2026-07-02",
    )
    summary_path = data_dir / "summaries" / "2501.01234.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.json").write_text(
        """
{
  "date": "2026-07-02",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2501.01234",
      "title": "Agent Memory Systems",
      "recommendation_level": "high",
      "reason": "Matches preference."
    },
    {
      "rank": 2,
      "arxiv_id": "2501.05678",
      "title": "Retrieval Agents",
      "recommendation_level": "medium",
      "reason": "Somewhat relevant."
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["review", "--config", str(config_path), "--date", "2026-07-02"],
        input="high\n\n",
    )

    assert result.exit_code == 0
    assert "已存在, 跳过: 2501.01234" in result.output
    assert str(summary_path) in result.output


def test_noninteractive_review_selects_high_and_updates_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path, data_dir, memory_dir = _review_fixture(tmp_path)
    calls: list[tuple[list[str], bool]] = []

    def fake_summarize_many(cfg, arxiv_ids: list[str], force: bool = False):
        calls.append((arxiv_ids, force))
        summary_dir = cfg.storage.data_dir / "summaries"
        summary_dir.mkdir(parents=True, exist_ok=True)
        for arxiv_id in arxiv_ids:
            (summary_dir / f"{arxiv_id}.md").write_text("Generated summary.", encoding="utf-8")
        return SummarizeBatchResult(succeeded=arxiv_ids, skipped=[], failed={})

    monkeypatch.setattr(cli_module, "summarize_many", fake_summarize_many)

    result = runner.invoke(
        app,
        [
            "review",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--select",
            "high",
            "--yes",
        ],
    )

    assert result.exit_code == 0
    assert calls == [(["2501.01234", "2501.09999"], False)]
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].selected is True
    assert state["2501.01234"].summarized is True
    assert state["2501.01234"].skipped is False
    assert state["2501.09999"].selected is True
    assert state["2501.09999"].summarized is True
    assert state["2501.05678"].selected is False
    assert state["2501.05678"].skipped is True
    assert not (memory_dir / "feedback_log.md").exists()


def test_noninteractive_review_does_not_record_feedback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config_path, data_dir, memory_dir = _review_fixture(tmp_path)

    def fail_record_feedback(cfg, arxiv_id: str, note: str) -> None:
        raise AssertionError("non-interactive review must not record feedback")

    monkeypatch.setattr(cli_module, "_record_feedback", fail_record_feedback)
    monkeypatch.setattr(
        cli_module,
        "summarize_many",
        lambda cfg, arxiv_ids, force=False: SummarizeBatchResult(
            succeeded=list(arxiv_ids),
            skipped=[],
            failed={},
        ),
    )

    result = runner.invoke(
        app,
        [
            "review",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--select",
            "1",
            "--yes",
        ],
    )

    assert result.exit_code == 0
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].feedback_added is False
    assert not (memory_dir / "feedback_log.md").exists()


def test_noninteractive_review_skips_existing_summary(tmp_path: Path) -> None:
    config_path, data_dir, _memory_dir = _review_fixture(tmp_path)
    summary_path = data_dir / "summaries" / "2501.01234.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "review",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--select",
            "1",
            "--yes",
        ],
    )

    assert result.exit_code == 0
    assert "2501.01234" in result.output
    assert str(summary_path) in result.output
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].selected is True
    assert state["2501.01234"].summarized is True


def test_noninteractive_review_continues_after_single_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path, data_dir, _memory_dir = _review_fixture(tmp_path)

    def fake_summarize_many(cfg, arxiv_ids: list[str], force: bool = False):
        return SummarizeBatchResult(
            succeeded=["2501.09999"],
            skipped=[],
            failed={"2501.01234": "download failed"},
        )

    monkeypatch.setattr(cli_module, "summarize_many", fake_summarize_many)

    result = runner.invoke(
        app,
        [
            "review",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--select",
            "high",
            "--yes",
        ],
    )

    assert result.exit_code == 1
    assert "download failed" in result.output
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].selected is True
    assert state["2501.01234"].summarized is False
    assert state["2501.09999"].selected is True
    assert state["2501.09999"].summarized is True


def test_noninteractive_review_requires_yes_for_select(tmp_path: Path) -> None:
    config_path, _data_dir, _memory_dir = _review_fixture(tmp_path)

    result = runner.invoke(
        app,
        [
            "review",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--select",
            "high",
        ],
    )

    assert result.exit_code == 1
    assert "--select" in result.output
    assert "--yes" in result.output
    assert "Traceback" not in result.output


def _review_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    config_path = tmp_path / "config.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many(
        [
            _paper("2501.01234", "Agent Memory Systems"),
            _paper("2501.05678", "Retrieval Agents"),
            _paper("2501.09999", "Preference Learning"),
        ],
        "2026-07-02",
    )
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.json").write_text(
        """
{
  "date": "2026-07-02",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2501.01234",
      "title": "Agent Memory Systems",
      "recommendation_level": "high",
      "reason": "Matches preference."
    },
    {
      "rank": 2,
      "arxiv_id": "2501.05678",
      "title": "Retrieval Agents",
      "recommendation_level": "medium",
      "reason": "Somewhat relevant."
    },
    {
      "rank": 3,
      "arxiv_id": "2501.09999",
      "title": "Preference Learning",
      "recommendation_level": "high",
      "reason": "Also relevant."
    }
  ]
}
""",
        encoding="utf-8",
    )
    return config_path, data_dir, memory_dir
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].selected is True
    assert state["2501.01234"].summarized is True
    assert state["2501.05678"].selected is False
    assert state["2501.05678"].skipped is True


def test_review_records_feedback_per_selected_paper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "")
    config_path = tmp_path / "config.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many(
        [
            _paper("2501.01234", "Agent Memory Systems"),
            _paper("2501.05678", "Retrieval Agents"),
        ],
        "2026-07-02",
    )
    summary_dir = data_dir / "summaries"
    summary_dir.mkdir(parents=True, exist_ok=True)
    (summary_dir / "2501.01234.md").write_text("Existing summary.", encoding="utf-8")
    (summary_dir / "2501.05678.md").write_text("Existing summary.", encoding="utf-8")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.json").write_text(
        """
{
  "date": "2026-07-02",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2501.01234",
      "title": "Agent Memory Systems",
      "recommendation_level": "high",
      "reason": "Matches preference."
    },
    {
      "rank": 2,
      "arxiv_id": "2501.05678",
      "title": "Retrieval Agents",
      "recommendation_level": "high",
      "reason": "Also relevant."
    }
  ]
}
""",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["review", "--config", str(config_path), "--date", "2026-07-02"],
        input="1,2\nuseful first\n\n",
    )

    assert result.exit_code == 0
    feedback_log = (memory_dir / "feedback_log.md").read_text(encoding="utf-8")
    assert "- arXiv ID: 2501.01234" in feedback_log
    assert "- 反馈: useful first" in feedback_log
    assert "- arXiv ID: 2501.05678" not in feedback_log
    state = ReadingStateStore(data_dir).load("2026-07-02")
    assert state["2501.01234"].feedback_added is True
    assert state["2501.05678"].feedback_added is False


def test_summarize_command_prints_skipped_summary_path(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many([_paper("2501.01234", "Agent Memory Systems")], "2026-07-02")
    summary_path = data_dir / "summaries" / "2501.01234.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")

    result = runner.invoke(app, ["summarize", "2501.01234", "--config", str(config_path)])

    assert result.exit_code == 0
    assert "已存在, 跳过: 2501.01234" in result.output
    assert str(summary_path) in result.output
