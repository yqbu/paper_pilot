import json
from pathlib import Path

from typer.testing import CliRunner

import paper_pilot.cli as cli_module
from paper_pilot.cli import app
from paper_pilot.papers.models import Paper
from paper_pilot.papers.store import PaperStore
from paper_pilot.reading_state import ReadingStateStore
from paper_pilot.retriever.local_index import LocalSearchIndex


runner = CliRunner()


def test_init_command_creates_config_and_memory(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"

    result = runner.invoke(
        app,
        [
            "init",
            "--config",
            str(config_path),
            "--data-dir",
            str(data_dir),
            "--memory-dir",
            str(memory_dir),
        ],
    )

    assert result.exit_code == 0
    assert config_path.exists()
    assert (memory_dir / "preference.md").exists()


def test_ingest_manual_command_saves_parsed_papers(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    email_path = tmp_path / "email.txt"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    email_path.write_text(
        """
arXiv:2501.01234 [cs.AI]
Title: Agent Memory Systems
Authors: Alice Chen
Abstract: We study memory systems for agents.
""",
        encoding="utf-8",
    )
    runner.invoke(
        app,
        ["init", "--config", str(config_path), "--data-dir", str(data_dir), "--memory-dir", str(memory_dir)],
    )

    result = runner.invoke(
        app,
        [
            "ingest",
            "--config",
            str(config_path),
            "--source",
            "manual",
            "--file",
            str(email_path),
            "--date",
            "2026-07-01",
        ],
    )

    assert result.exit_code == 0
    assert "解析并保存 1 篇论文" in result.output
    assert (data_dir / "papers" / "by_date" / "2026-07-01.json").exists()


def test_ingest_imap_passes_date_as_message_filter(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
email:
  username: "reader@qq.com"
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_EMAIL_PASSWORD", "secret")
    calls: list[tuple[int, str | None]] = []

    class FakeImapEmailSource:
        def __init__(self, **kwargs) -> None:
            pass

        def load_latest(self, limit: int = 50, target_date: str | None = None):
            calls.append((limit, target_date))
            return [
                cli_module.LoadedEmail(
                    message_id="42",
                    subject="target cs daily",
                    body=(
                        "arXiv:2607.00001\n"
                        "Title: Agent Memory Systems\n"
                        "Authors: Alice Chen\n"
                        "Abstract: We study memory systems for agents.\n"
                    ),
                    received_date=target_date,
                )
            ]

    monkeypatch.setattr(cli_module, "ImapEmailSource", FakeImapEmailSource)

    result = runner.invoke(
        app,
        ["ingest", "--config", str(config_path), "--source", "imap", "--date", "2026-07-02", "--limit", "50"],
    )

    assert result.exit_code == 0
    assert calls == [(50, "2026-07-02")]
    assert "解析并保存 1 篇论文: 2026-07-02" in result.output


def test_ingest_limit_caps_imported_papers_not_checked_emails(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
email:
  username: "reader@qq.com"
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_EMAIL_PASSWORD", "secret")
    calls: list[tuple[int, str | None]] = []

    class FakeImapEmailSource:
        def __init__(self, **kwargs) -> None:
            pass

        def load_latest(self, limit: int = 50, target_date: str | None = None):
            calls.append((limit, target_date))
            return [
                cli_module.LoadedEmail(
                    message_id="42",
                    subject="target cs daily",
                    body=(
                        "arXiv:2607.00001\n"
                        "Title: First Paper\n"
                        "Authors: Alice Chen\n"
                        "Abstract: First abstract.\n\n"
                        "arXiv:2607.00002\n"
                        "Title: Second Paper\n"
                        "Authors: Bob Chen\n"
                        "Abstract: Second abstract.\n\n"
                        "arXiv:2607.00003\n"
                        "Title: Third Paper\n"
                        "Authors: Carol Chen\n"
                        "Abstract: Third abstract.\n"
                    ),
                    received_date=target_date,
                )
            ]

    monkeypatch.setattr(cli_module, "ImapEmailSource", FakeImapEmailSource)

    result = runner.invoke(
        app,
        ["ingest", "--config", str(config_path), "--source", "imap", "--date", "2026-07-02", "--limit", "2"],
    )

    papers = PaperStore(data_dir).load_by_date("2026-07-02")
    assert result.exit_code == 0
    assert calls == [(50, "2026-07-02")]
    assert "解析并保存 2 篇论文: 2026-07-02" in result.output
    assert [paper.arxiv_id for paper in papers] == ["2607.00001", "2607.00002"]


def test_ingest_mail_limit_controls_imap_message_scan_count(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
email:
  username: "reader@qq.com"
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_EMAIL_PASSWORD", "secret")
    calls: list[tuple[int, str | None]] = []

    class FakeImapEmailSource:
        def __init__(self, **kwargs) -> None:
            pass

        def load_latest(self, limit: int = 50, target_date: str | None = None):
            calls.append((limit, target_date))
            return []

    monkeypatch.setattr(cli_module, "ImapEmailSource", FakeImapEmailSource)

    result = runner.invoke(
        app,
        [
            "ingest",
            "--config",
            str(config_path),
            "--source",
            "imap",
            "--date",
            "2026-07-02",
            "--mail-limit",
            "80",
        ],
    )

    assert result.exit_code == 0
    assert calls == [(80, "2026-07-02")]


def test_recommend_missing_api_key_tells_user_to_set_environment_variable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "")
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    runner.invoke(
        app,
        ["init", "--config", str(config_path), "--data-dir", str(data_dir), "--memory-dir", str(memory_dir)],
    )
    PaperStore(data_dir).save_many(
        [
            Paper(
                arxiv_id="2607.00001",
                title="Agent Memory Systems",
                authors=["Alice"],
                abstract="A paper about agent memory.",
                arxiv_url="https://arxiv.org/abs/2607.00001",
                pdf_url="https://arxiv.org/pdf/2607.00001",
                source_email_id="sample",
                ingested_at="2026-07-02T08:00:00+08:00",
            )
        ],
        "2026-07-02",
    )

    result = runner.invoke(app, ["recommend", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 1
    assert "请设置环境变量 PAPER_PILOT_API_KEY" in result.output


def test_status_command_summarizes_reading_state(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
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
    state_store = ReadingStateStore(data_dir)
    state_store.upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2501.01234", "title": "Agent Memory Systems"},
            {"arxiv_id": "2501.05678", "title": "Retrieval Agents"},
            {"arxiv_id": "2501.09999", "title": "Preference Learning"},
        ],
    )
    state_store.mark_selected("2026-07-02", ["2501.01234"])
    state_store.mark_summarized("2026-07-02", ["2501.01234"])
    state_store.mark_skipped("2026-07-02", ["2501.05678"])
    state_store.mark_feedback_added("2026-07-02", ["2501.01234"])

    result = runner.invoke(app, ["status", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert "2026-07-02 阅读状态" in result.output
    assert "推荐总数: 3" in result.output
    assert "已选择数量: 1" in result.output
    assert "已总结数量: 1" in result.output
    assert "已跳过数量: 1" in result.output
    assert "已反馈数量: 1" in result.output
    assert "未读/未处理推荐:" in result.output
    assert "2501.09999 | Preference Learning" in result.output
    assert "2501.05678 | Retrieval Agents" not in result.output


def test_status_command_guides_when_reading_state_is_missing(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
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

    result = runner.invoke(app, ["status", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert "没有找到 2026-07-02 的 reading state" in result.output
    assert "paper-pilot recommend --date 2026-07-02" in result.output
    assert "paper-pilot review --date 2026-07-02" in result.output
    assert "paper-pilot review --date 2026-07-02 --select high --yes" in result.output


def test_ask_command_prints_traceable_local_sources(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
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
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Local retrieval evidence grounds the answer.", encoding="utf-8")

    class FakeLLM:
        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            return "The answer is grounded in local retrieval evidence."

    monkeypatch.setattr(cli_module, "_llm", lambda cfg, task="default": FakeLLM())

    result = runner.invoke(
        app,
        ["ask", "2607.00001", "What grounds the answer?", "--config", str(config_path)],
    )

    assert result.exit_code == 0
    assert "The answer is grounded in local retrieval evidence." in result.output
    assert "Sources:" in result.output
    assert str(text_path) in result.output
    assert "Local retrieval evidence grounds the answer." in result.output


def test_ask_command_reports_missing_text_without_traceback(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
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

    result = runner.invoke(
        app,
        ["ask", "2607.00001", "What evidence?", "--config", str(config_path)],
    )

    assert result.exit_code == 1
    assert "未找到本地论文正文: 2607.00001" in result.output
    assert "请先运行 summarize" in result.output
    assert "Traceback" not in result.output


def test_ask_date_command_answers_across_local_texts(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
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
            Paper(
                arxiv_id="2607.00001",
                title="Retrieval Agents",
                authors=["Alice"],
                abstract="A paper about retrieval agents.",
                arxiv_url="https://arxiv.org/abs/2607.00001",
                pdf_url="https://arxiv.org/pdf/2607.00001",
                source_email_id="sample",
                ingested_at="2026-07-02T08:00:00+08:00",
            ),
            Paper(
                arxiv_id="2607.00002",
                title="Memory Agents",
                authors=["Bob"],
                abstract="A paper about memory agents.",
                arxiv_url="https://arxiv.org/abs/2607.00002",
                pdf_url="https://arxiv.org/pdf/2607.00002",
                source_email_id="sample",
                ingested_at="2026-07-02T08:00:00+08:00",
            ),
        ],
        "2026-07-02",
    )
    first_text_path = data_dir / "texts" / "2607.00001.txt"
    second_text_path = data_dir / "texts" / "2607.00002.txt"
    first_text_path.parent.mkdir(parents=True, exist_ok=True)
    first_text_path.write_text("Retrieval agents ground answers in local evidence.", encoding="utf-8")
    second_text_path.write_text("Memory agents reuse local preference evidence.", encoding="utf-8")

    class FakeLLM:
        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            return "The date answer combines local evidence."

    monkeypatch.setattr(cli_module, "_llm", lambda cfg, task="default": FakeLLM())

    result = runner.invoke(
        app,
        ["ask-date", "--date", "2026-07-02", "How do agents use local evidence?", "--config", str(config_path)],
    )

    assert result.exit_code == 0
    assert "The date answer combines local evidence." in result.output
    assert "Sources:" in result.output
    assert str(first_text_path) in result.output
    assert str(second_text_path) in result.output
    assert "Retrieval agents ground answers in local evidence." in result.output
    assert "Memory agents reuse local preference evidence." in result.output


def test_ask_date_filters_by_recommendation_level(tmp_path: Path, monkeypatch) -> None:
    config_path, data_dir = _qa_selection_fixture(tmp_path)
    asked_sources: list[str] = []

    class FakeAnswerer:
        def __init__(self, llm, retriever) -> None:
            pass

        def answer_many(self, text_paths, question: str, web_results):
            asked_sources.extend(Path(path).name for path in text_paths)
            return "filtered answer"

    monkeypatch.setattr(cli_module, "PaperAnswerer", FakeAnswerer)

    result = runner.invoke(
        app,
        [
            "ask-date",
            "--date",
            "2026-07-02",
            "--select",
            "high",
            "What evidence?",
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0
    assert result.output.strip() == "filtered answer"
    assert asked_sources == ["2607.00001.txt", "2607.00003.txt"]


def test_ask_date_filters_by_reading_state(tmp_path: Path, monkeypatch) -> None:
    config_path, data_dir = _qa_selection_fixture(tmp_path)
    ReadingStateStore(data_dir).mark_selected("2026-07-02", ["2607.00002"])
    asked_sources: list[str] = []

    class FakeAnswerer:
        def __init__(self, llm, retriever) -> None:
            pass

        def answer_many(self, text_paths, question: str, web_results):
            asked_sources.extend(Path(path).name for path in text_paths)
            return "selected answer"

    monkeypatch.setattr(cli_module, "PaperAnswerer", FakeAnswerer)

    result = runner.invoke(
        app,
        [
            "ask-date",
            "--date",
            "2026-07-02",
            "--select",
            "selected",
            "What evidence?",
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0
    assert result.output.strip() == "selected answer"
    assert asked_sources == ["2607.00002.txt"]


def test_ask_date_filters_by_all_supported_state_labels(tmp_path: Path, monkeypatch) -> None:
    config_path, data_dir = _qa_selection_fixture(tmp_path)
    state_store = ReadingStateStore(data_dir)
    state_store.mark_feedback_added("2026-07-02", ["2607.00003"])
    state_store.mark_skipped("2026-07-02", ["2607.00002"])
    asked_by_label: dict[str, list[str]] = {}

    class FakeAnswerer:
        def __init__(self, llm, retriever) -> None:
            pass

        def answer_many(self, text_paths, question: str, web_results):
            asked_by_label[question] = [Path(path).name for path in text_paths]
            return f"{question} answer"

    monkeypatch.setattr(cli_module, "PaperAnswerer", FakeAnswerer)

    expected = {
        "summarized": ["2607.00001.txt", "2607.00002.txt", "2607.00003.txt"],
        "indexed": ["2607.00001.txt"],
        "feedback": ["2607.00003.txt"],
        "skipped": ["2607.00002.txt"],
    }
    for label in expected:
        result = runner.invoke(
            app,
            [
                "ask-date",
                "--date",
                "2026-07-02",
                "--select",
                label,
                label,
                "--config",
                str(config_path),
            ],
        )
        assert result.exit_code == 0

    assert asked_by_label == expected


def test_ask_date_filters_by_explicit_arxiv_subset(tmp_path: Path, monkeypatch) -> None:
    config_path, _data_dir = _qa_selection_fixture(tmp_path)
    asked_sources: list[str] = []

    class FakeAnswerer:
        def __init__(self, llm, retriever) -> None:
            pass

        def answer_many(self, text_paths, question: str, web_results):
            asked_sources.extend(Path(path).name for path in text_paths)
            return "subset answer"

    monkeypatch.setattr(cli_module, "PaperAnswerer", FakeAnswerer)

    result = runner.invoke(
        app,
        [
            "ask-date",
            "--date",
            "2026-07-02",
            "--select",
            "2607.00002,2607.00003",
            "What evidence?",
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0
    assert result.output.strip() == "subset answer"
    assert asked_sources == ["2607.00002.txt", "2607.00003.txt"]


def test_compare_command_outputs_structured_markdown_for_ids(tmp_path: Path, monkeypatch) -> None:
    config_path, _data_dir = _qa_selection_fixture(tmp_path)

    class FakeLLM:
        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            assert "2607.00001" in user_prompt
            assert "2607.00002" in user_prompt
            return (
                "## 方法\n\nA vs B.\n\n"
                "## 证据\n\nLocal evidence.\n\n"
                "## 数据集\n\nDataset notes.\n\n"
                "## 局限\n\nLimitations.\n\n"
                "## 可复现性\n\nReproducibility.\n\n"
                "## 适合后续阅读的理由\n\nReasons."
            )

    monkeypatch.setattr(cli_module, "_llm", lambda cfg, task="default": FakeLLM())

    result = runner.invoke(
        app,
        ["compare", "2607.00001", "2607.00002", "--config", str(config_path)],
    )

    assert result.exit_code == 0
    assert "## 方法" in result.output
    assert "## 证据" in result.output
    assert "## 数据集" in result.output
    assert "## 局限" in result.output
    assert "## 可复现性" in result.output
    assert "## 适合后续阅读的理由" in result.output
    assert "Sources:" in result.output


def test_compare_command_selects_high_papers_for_date(tmp_path: Path, monkeypatch) -> None:
    config_path, _data_dir = _qa_selection_fixture(tmp_path)
    prompts: list[str] = []

    class FakeLLM:
        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            prompts.append(user_prompt)
            return "## 方法\n\nCompared high papers."

    monkeypatch.setattr(cli_module, "_llm", lambda cfg, task="default": FakeLLM())

    result = runner.invoke(
        app,
        [
            "compare",
            "--date",
            "2026-07-02",
            "--select",
            "high",
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0
    assert "Compared high papers." in result.output
    assert len(prompts) == 1
    assert "2607.00001" in prompts[0]
    assert "2607.00003" in prompts[0]
    assert "2607.00002" not in prompts[0]


def test_compare_command_reports_missing_local_text_without_traceback(tmp_path: Path) -> None:
    config_path, data_dir = _qa_selection_fixture(tmp_path)
    (data_dir / "texts" / "2607.00002.txt").unlink()

    result = runner.invoke(
        app,
        ["compare", "2607.00001", "2607.00002", "--config", str(config_path)],
    )

    assert result.exit_code == 1
    assert "缺少本地正文" in result.output
    assert "2607.00002" in result.output
    assert "Traceback" not in result.output


def test_index_command_builds_indexes_for_date(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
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
            Paper(
                arxiv_id="2607.00001",
                title="Retrieval Agents",
                authors=["Alice"],
                abstract="A paper about retrieval agents.",
                arxiv_url="https://arxiv.org/abs/2607.00001",
                pdf_url="https://arxiv.org/pdf/2607.00001",
                source_email_id="sample",
                ingested_at="2026-07-02T08:00:00+08:00",
            )
        ],
        "2026-07-02",
    )
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Indexed local evidence.", encoding="utf-8")

    result = runner.invoke(app, ["index", "--date", "2026-07-02", "--config", str(config_path)])

    assert result.exit_code == 0
    assert "索引已生成: 2607.00001" in result.output
    assert (data_dir / "search_index" / "2607.00001.json").exists()


def test_ask_command_uses_existing_local_index(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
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
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Indexed evidence should be cited.", encoding="utf-8")
    LocalSearchIndex(data_dir / "search_index").build(text_path, "2607.00001")
    text_path.write_text("Changed source text should not replace the built index.", encoding="utf-8")

    class FakeLLM:
        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            return "The answer comes from the local index."

    monkeypatch.setattr(cli_module, "_llm", lambda cfg, task="default": FakeLLM())

    result = runner.invoke(
        app,
        ["ask", "2607.00001", "What evidence is cited?", "--config", str(config_path)],
    )

    assert result.exit_code == 0
    assert "The answer comes from the local index." in result.output
    assert "Indexed evidence should be cited." in result.output
    assert "Changed source text should not replace" not in result.output


def test_daily_command_prepares_indexes_and_report_without_review(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many(
        [
            _sample_paper("2607.00001", "Retrieval Agents"),
            _sample_paper("2607.00002", "Memory Agents"),
        ],
        "2026-07-02",
    )
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Local evidence for indexing.", encoding="utf-8")
    summary_path = data_dir / "summaries" / "2607.00001.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")

    def fake_recommend_for_date(cfg, date: str) -> Path:
        recommendation_dir = cfg.storage.data_dir / "recommendations"
        recommendation_dir.mkdir(parents=True, exist_ok=True)
        markdown_path = recommendation_dir / f"{date}.md"
        markdown_path.write_text("# 推荐", encoding="utf-8")
        _write_recommendation_json(recommendation_dir / f"{date}.json", date)
        return markdown_path

    monkeypatch.setattr(cli_module, "_recommend_for_date", fake_recommend_for_date)

    result = runner.invoke(
        app,
        [
            "daily",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--steps",
            "recommend,status,index,report",
        ],
    )

    report_path = data_dir / "reports" / "2026-07-02.md"
    assert result.exit_code == 0
    assert "每日准备日期: 2026-07-02" in result.output
    assert "推荐已生成:" in result.output
    assert "索引已生成: 2607.00001" in result.output
    assert "索引跳过: 2607.00002" in result.output
    assert "每日报告已生成:" in result.output
    assert "paper-pilot review --date 2026-07-02" in result.output
    assert "每日准备完成." in result.output
    assert report_path.exists()
    report = report_path.read_text(encoding="utf-8")
    assert "当天论文数量: 2" in report
    assert f"推荐 Markdown: {data_dir / 'recommendations' / '2026-07-02.md'}" in report
    assert "已总结论文" in report
    assert "2607.00001 | Retrieval Agents" in report
    assert "已建立索引论文" in report
    assert "未处理推荐" in report
    assert "2607.00002 | Memory Agents" in report
    assert "paper-pilot review --date 2026-07-02" in report
    assert "paper-pilot review --date 2026-07-02 --select high --yes" in report


def test_cli_commands_use_stage_llm_models(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
llm:
  base_url: "https://example.test/v1"
  model: "default-model"
llm_tasks:
  recommend:
    model: "recommend-model"
  summarize:
    model: "summarize-model"
  ask:
    model: "ask-model"
  feedback:
    model: "feedback-model"
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret")
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Local evidence.", encoding="utf-8")
    models: list[str] = []

    class FakeLLMClient:
        def __init__(self, base_url: str, api_key: str, model: str, extra_body: dict) -> None:
            self.model = model

        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            models.append(self.model)
            if self.model == "recommend-model":
                return json.dumps(
                    {
                        "date": "2026-07-02",
                        "items": [
                            {
                                "rank": 1,
                                "arxiv_id": "2607.00001",
                                "title": "Retrieval Agents",
                                "recommendation_level": "high",
                                "reason": "Matches preference.",
                            }
                        ],
                    }
                )
            if self.model == "feedback-model":
                return "# 偏好\n\n- Updated."
            return f"response from {self.model}"

    monkeypatch.setattr(cli_module, "LLMClient", FakeLLMClient)
    monkeypatch.setattr(cli_module, "download_pdf", lambda url, path: Path(path))
    monkeypatch.setattr(cli_module, "extract_pdf_text", lambda pdf, text: "Extracted text.")

    recommend_result = runner.invoke(app, ["recommend", "--config", str(config_path), "--date", "2026-07-02"])
    summarize_result = runner.invoke(app, ["summarize", "2607.00001", "--config", str(config_path), "--force"])
    ask_result = runner.invoke(
        app,
        ["ask", "2607.00001", "What is local?", "--config", str(config_path)],
    )
    feedback_result = runner.invoke(
        app,
        ["feedback", "2607.00001", "--note", "Useful.", "--config", str(config_path)],
    )

    assert recommend_result.exit_code == 0
    assert summarize_result.exit_code == 0
    assert ask_result.exit_code == 0
    assert feedback_result.exit_code == 0
    assert models == ["recommend-model", "summarize-model", "ask-model", "feedback-model"]


def test_ask_date_uses_ask_stage_llm(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
llm:
  model: "default-model"
llm_tasks:
  ask:
    model: "ask-model"
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret")
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Local evidence.", encoding="utf-8")
    models: list[str] = []

    class FakeLLMClient:
        def __init__(self, base_url: str, api_key: str, model: str, extra_body: dict) -> None:
            self.model = model

        def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
            models.append(self.model)
            return "ask-date answer"

    monkeypatch.setattr(cli_module, "LLMClient", FakeLLMClient)

    result = runner.invoke(
        app,
        ["ask-date", "--date", "2026-07-02", "What evidence?", "--config", str(config_path)],
    )

    assert result.exit_code == 0
    assert models == ["ask-model"]


def test_daily_can_skip_existing_recommendation(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = recommendation_dir / "2026-07-02.md"
    markdown_path.write_text("# Existing", encoding="utf-8")
    _write_recommendation_json(recommendation_dir / "2026-07-02.json", "2026-07-02")

    def fail_recommend(cfg, date: str) -> Path:
        raise AssertionError("recommend should be skipped")

    monkeypatch.setattr(cli_module, "_recommend_for_date", fail_recommend)

    result = runner.invoke(
        app,
        [
            "daily",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--steps",
            "recommend",
            "--skip-existing-recommendation",
        ],
    )

    assert result.exit_code == 0
    assert "推荐已存在, 跳过:" in result.output
    assert (data_dir / "reading_state" / "2026-07-02.json").exists()


def test_daily_force_recommend_regenerates_existing_recommendation(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.md").write_text("# Existing", encoding="utf-8")
    _write_recommendation_json(recommendation_dir / "2026-07-02.json", "2026-07-02")
    calls: list[str] = []

    def fake_recommend(cfg, date: str) -> Path:
        calls.append(date)
        markdown_path = cfg.storage.data_dir / "recommendations" / f"{date}.md"
        markdown_path.write_text("# Regenerated", encoding="utf-8")
        _write_recommendation_json(markdown_path.with_suffix(".json"), date)
        return markdown_path

    monkeypatch.setattr(cli_module, "_recommend_for_date", fake_recommend)

    result = runner.invoke(
        app,
        [
            "daily",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--steps",
            "recommend",
            "--force-recommend",
        ],
    )

    assert result.exit_code == 0
    assert calls == ["2026-07-02"]
    assert "# Regenerated" in (recommendation_dir / "2026-07-02.md").read_text(encoding="utf-8")


def test_daily_skips_existing_index_unless_force_index(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Fresh local evidence.", encoding="utf-8")
    index_path = data_dir / "search_index" / "2607.00001.json"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text('{"old": true}', encoding="utf-8")

    skip_result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "index"],
    )
    force_result = runner.invoke(
        app,
        [
            "daily",
            "--config",
            str(config_path),
            "--date",
            "2026-07-02",
            "--steps",
            "index",
            "--force-index",
        ],
    )

    assert skip_result.exit_code == 0
    assert "索引跳过: 2607.00001 | 索引已存在" in skip_result.output
    assert force_result.exit_code == 0
    assert "索引已生成: 2607.00001" in force_result.output
    assert "Fresh local evidence." in index_path.read_text(encoding="utf-8")


def test_daily_report_includes_v06_quality_sections_and_commands(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many(
        [
            _sample_paper("2607.00001", "Retrieval Agents"),
            _sample_paper("2607.00002", "Memory Agents"),
            _sample_paper("2607.00003", "Unclear Agents"),
        ],
        "2026-07-02",
    )
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.md").write_text("# 推荐", encoding="utf-8")
    (recommendation_dir / "2026-07-02.json").write_text(
        json.dumps(
            {
                "date": "2026-07-02",
                "items": [
                    {
                        "rank": 1,
                        "arxiv_id": "2607.00001",
                        "title": "Retrieval Agents",
                        "recommendation_level": "high",
                        "reason": "Matches preference.",
                    },
                    {
                        "rank": 2,
                        "arxiv_id": "2607.00002",
                        "title": "Memory Agents",
                        "recommendation_level": "medium",
                        "reason": "Useful follow-up.",
                    },
                    {
                        "rank": 3,
                        "arxiv_id": "2607.00003",
                        "title": "Unclear Agents",
                        "recommendation_level": "experimental",
                        "reason": "Needs manual triage.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Summarized text.", encoding="utf-8")
    summary_path = data_dir / "summaries" / "2607.00001.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")
    ReadingStateStore(data_dir).upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2607.00001", "title": "Retrieval Agents"},
            {"arxiv_id": "2607.00002", "title": "Memory Agents"},
            {"arxiv_id": "2607.00003", "title": "Unclear Agents"},
        ],
    )
    ReadingStateStore(data_dir).mark_summarized("2026-07-02", ["2607.00001"])

    result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "report"],
    )

    report = (data_dir / "reports" / "2026-07-02.md").read_text(encoding="utf-8")
    assert result.exit_code == 0
    assert "## 推荐等级统计" in report
    assert "- high: 1" in report
    assert "- medium: 1" in report
    assert "- low: 0" in report
    assert "- unknown: 1" in report
    assert "## 推荐但没有正文" in report
    assert "2607.00002 | Memory Agents" in report
    assert "## 有正文但没有索引" in report
    assert "2607.00001 | Retrieval Agents" in report
    assert "## 已总结但未反馈" in report
    assert "paper-pilot summarize 2607.00002" in report
    assert "paper-pilot index 2607.00001" in report
    assert 'paper-pilot ask 2607.00001 "这篇论文的核心证据是什么?"' in report
    assert 'paper-pilot ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"' in report
    assert "paper-pilot compare --date 2026-07-02 --select summarized" in report
    assert "paper-pilot review --date 2026-07-02" in report
    assert "paper-pilot review --date 2026-07-02 --select high --yes" in report


def test_doctor_reports_ready_project_without_exposing_secrets(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".env").write_text(
        "PAPER_PILOT_API_KEY=secret-key\nPAPER_PILOT_EMAIL_PASSWORD=email-secret\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret-key")
    monkeypatch.setenv("PAPER_PILOT_EMAIL_PASSWORD", "email-secret")
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.md").write_text("# 推荐", encoding="utf-8")
    _write_recommendation_json(recommendation_dir / "2026-07-02.json", "2026-07-02")
    ReadingStateStore(data_dir).upsert_recommended(
        "2026-07-02",
        [{"arxiv_id": "2607.00001", "title": "Retrieval Agents"}],
    )
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Indexed local evidence.", encoding="utf-8")
    summary_path = data_dir / "summaries" / "2607.00001.md"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("Existing summary.", encoding="utf-8")
    LocalSearchIndex(data_dir / "search_index").build(text_path, "2607.00001")
    report_path = data_dir / "reports" / "2026-07-02.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("# Report", encoding="utf-8")

    result = runner.invoke(app, ["doctor", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert "Status: OK" in result.output
    assert "配置文件: 存在" in result.output
    assert ".env: 存在" in result.output
    assert "PAPER_PILOT_API_KEY: 已设置" in result.output
    assert "PAPER_PILOT_EMAIL_PASSWORD: 已设置" in result.output
    assert "secret-key" not in result.output
    assert "email-secret" not in result.output
    assert "论文列表: 存在, 1 篇" in result.output
    assert "推荐 JSON: 存在, 2 条" in result.output
    assert "reading state: 存在, 1 条" in result.output
    assert "正文: 1/1 已存在" in result.output
    assert "索引: 1/1 已存在" in result.output
    assert "报告: 存在" in result.output


def test_doctor_guides_missing_config_and_date_data(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("PAPER_PILOT_API_KEY", raising=False)
    monkeypatch.delenv("PAPER_PILOT_EMAIL_PASSWORD", raising=False)
    config_path = tmp_path / "missing.yaml"
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["doctor", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert "Status: ERROR" in result.output
    assert "配置文件: 缺失" in result.output
    assert "PAPER_PILOT_API_KEY: 缺失" in result.output
    assert "PAPER_PILOT_EMAIL_PASSWORD: 缺失" in result.output
    assert "论文列表: 缺失" in result.output
    assert "推荐 JSON: 缺失" in result.output
    assert "paper-pilot init" in result.output
    assert "paper-pilot ingest --source imap --date 2026-07-02" in result.output


def test_doctor_reports_invalid_config_without_traceback(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    config_path.write_text("- invalid", encoding="utf-8")

    result = runner.invoke(app, ["doctor", "--config", str(config_path)])

    assert result.exit_code == 1
    assert "Status: ERROR" in result.output
    assert "配置读取失败:" in result.output
    assert "Traceback" not in result.output


def test_doctor_reports_warn_for_repairable_date_gaps(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    for directory in [
        data_dir / "papers" / "by_date",
        data_dir / "recommendations",
        data_dir / "reading_state",
        data_dir / "summaries",
        data_dir / "texts",
        data_dir / "search_index",
        data_dir / "reports",
    ]:
        directory.mkdir(parents=True, exist_ok=True)
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")

    result = runner.invoke(app, ["doctor", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert "Status: WARN" in result.output
    assert "paper-pilot recommend --date 2026-07-02" in result.output
    assert "Traceback" not in result.output


def test_daily_command_uses_configured_default_date_without_today(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
automation:
  date_strategy: "configured"
  default_date: "2026-07-02"
  daily_steps: "report"
""",
        encoding="utf-8",
    )
    PaperStore(data_dir).save_many([_sample_paper("2607.00001", "Retrieval Agents")], "2026-07-02")

    result = runner.invoke(app, ["daily", "--config", str(config_path)])

    assert result.exit_code == 0
    assert "每日准备日期: 2026-07-02" in result.output
    assert (data_dir / "reports" / "2026-07-02.md").exists()


def test_daily_command_requires_date_when_no_default_is_configured(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    _write_minimal_config(config_path, tmp_path / "data", tmp_path / "memory")

    result = runner.invoke(app, ["daily", "--config", str(config_path), "--steps", "report"])

    assert result.exit_code == 1
    assert "请提供 --date 或配置 automation.default_date" in result.output


def test_daily_command_rejects_interactive_review_step(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    _write_minimal_config(config_path, tmp_path / "data", tmp_path / "memory")

    result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "review"],
    )

    assert result.exit_code == 1
    assert "daily 不会自动运行交互式 review" in result.output
    assert "paper-pilot review --date 2026-07-02" in result.output


def test_daily_command_rejects_unknown_step(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    _write_minimal_config(config_path, tmp_path / "data", tmp_path / "memory")

    result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "recommend,unknown"],
    )

    assert result.exit_code == 1
    assert "未知 daily 步骤: unknown" in result.output


def test_daily_report_includes_per_paper_status_labels(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many(
        [
            _sample_paper("2607.00001", "Retrieval Agents"),
            _sample_paper("2607.00002", "Memory Agents"),
            _sample_paper("2607.00003", "Skipped Agents"),
        ],
        "2026-07-02",
    )
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    _write_recommendation_json(recommendation_dir / "2026-07-02.json", "2026-07-02")
    state_store = ReadingStateStore(data_dir)
    state_store.upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2607.00001", "title": "Retrieval Agents"},
            {"arxiv_id": "2607.00002", "title": "Memory Agents"},
            {"arxiv_id": "2607.00003", "title": "Skipped Agents"},
        ],
    )
    state_store.mark_selected("2026-07-02", ["2607.00001"])
    state_store.mark_summarized("2026-07-02", ["2607.00001"])
    state_store.mark_feedback_added("2026-07-02", ["2607.00001"])
    state_store.mark_skipped("2026-07-02", ["2607.00003"])
    text_path = data_dir / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Indexed text.", encoding="utf-8")
    LocalSearchIndex(data_dir / "search_index").build(text_path, "2607.00001")

    result = runner.invoke(
        app,
        ["daily", "--config", str(config_path), "--date", "2026-07-02", "--steps", "report"],
    )

    report = (data_dir / "reports" / "2026-07-02.md").read_text(encoding="utf-8")
    assert result.exit_code == 0
    assert "## Paper Status Labels" in report
    assert "2607.00001 | Retrieval Agents | labels: recommended, selected, summarized, indexed, feedback" in report
    assert "2607.00002 | Memory Agents | labels: recommended" in report
    assert "2607.00003 | Skipped Agents | labels: recommended, skipped" in report


def test_feedback_status_shows_preference_summary_and_recent_feedback(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / "preference.md").write_text(
        "# 阅读偏好\n\n- 喜欢可复现实验.\n- 关注 agent memory.\n",
        encoding="utf-8",
    )
    (memory_dir / "feedback_log.md").write_text(
        "# 反馈记录\n"
        "\n## 2026-07-01T10:00:00+08:00\n\n"
        "- arXiv ID: 2607.00001\n"
        "- 反馈: old note\n"
        "\n## 2026-07-02T10:00:00+08:00\n\n"
        "- arXiv ID: 2607.00002\n"
        "- 反馈: useful evidence\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["feedback-status", "--config", str(config_path), "--limit", "1"])

    assert result.exit_code == 0
    assert "Preference Summary" in result.output
    assert "喜欢可复现实验" in result.output
    assert "Recent Feedback" in result.output
    assert "2607.00002" in result.output
    assert "useful evidence" in result.output
    assert "2607.00001" not in result.output


def test_feedback_status_guides_when_feedback_log_is_empty(tmp_path: Path) -> None:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)

    result = runner.invoke(app, ["feedback-status", "--config", str(config_path)])

    assert result.exit_code == 0
    assert "暂无反馈记录" in result.output
    assert "paper-pilot feedback" in result.output
    assert "Traceback" not in result.output


def test_feedback_dry_run_does_not_write_feedback_or_preference(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "")
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)
    preference_path = memory_dir / "preference.md"
    preference_path.write_text("# 阅读偏好\n\n- original preference.\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "feedback",
            "2607.00001",
            "--note",
            "prefer reproducible benchmark",
            "--dry-run",
            "--config",
            str(config_path),
        ],
    )

    assert result.exit_code == 0
    assert "Dry run" in result.output
    assert "2607.00001" in result.output
    assert "prefer reproducible benchmark" in result.output
    assert "未设置 PAPER_PILOT_API_KEY" in result.output
    assert "Traceback" not in result.output
    assert not (memory_dir / "feedback_log.md").exists()
    assert preference_path.read_text(encoding="utf-8") == "# 阅读偏好\n\n- original preference.\n"


def test_feedback_write_then_status_can_see_record(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "")
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)

    feedback_result = runner.invoke(
        app,
        [
            "feedback",
            "2607.00001",
            "--note",
            "useful follow-up",
            "--config",
            str(config_path),
        ],
    )
    status_result = runner.invoke(app, ["feedback-status", "--config", str(config_path)])

    assert feedback_result.exit_code == 0
    assert "偏好文档未更新" in feedback_result.output
    assert status_result.exit_code == 0
    assert "2607.00001" in status_result.output
    assert "useful follow-up" in status_result.output


def _write_minimal_config(config_path: Path, data_dir: Path, memory_dir: Path) -> None:
    config_path.write_text(
        f"""
storage:
  data_dir: "{data_dir.as_posix()}"
  memory_dir: "{memory_dir.as_posix()}"
""",
        encoding="utf-8",
    )


def _qa_selection_fixture(tmp_path: Path) -> tuple[Path, Path]:
    config_path = tmp_path / "config.local.yaml"
    data_dir = tmp_path / "data"
    memory_dir = tmp_path / "memory"
    _write_minimal_config(config_path, data_dir, memory_dir)
    PaperStore(data_dir).save_many(
        [
            _sample_paper("2607.00001", "Retrieval Agents"),
            _sample_paper("2607.00002", "Memory Agents"),
            _sample_paper("2607.00003", "Planning Agents"),
        ],
        "2026-07-02",
    )
    recommendation_dir = data_dir / "recommendations"
    recommendation_dir.mkdir(parents=True, exist_ok=True)
    (recommendation_dir / "2026-07-02.json").write_text(
        json.dumps(
            {
                "date": "2026-07-02",
                "items": [
                    {
                        "rank": 1,
                        "arxiv_id": "2607.00001",
                        "title": "Retrieval Agents",
                        "recommendation_level": "high",
                        "reason": "Matches preference.",
                    },
                    {
                        "rank": 2,
                        "arxiv_id": "2607.00002",
                        "title": "Memory Agents",
                        "recommendation_level": "medium",
                        "reason": "Useful follow-up.",
                    },
                    {
                        "rank": 3,
                        "arxiv_id": "2607.00003",
                        "title": "Planning Agents",
                        "recommendation_level": "high",
                        "reason": "Also relevant.",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    state_store = ReadingStateStore(data_dir)
    state_store.upsert_recommended(
        "2026-07-02",
        [
            {"arxiv_id": "2607.00001", "title": "Retrieval Agents"},
            {"arxiv_id": "2607.00002", "title": "Memory Agents"},
            {"arxiv_id": "2607.00003", "title": "Planning Agents"},
        ],
    )
    state_store.mark_summarized("2026-07-02", ["2607.00001", "2607.00002", "2607.00003"])
    text_dir = data_dir / "texts"
    text_dir.mkdir(parents=True, exist_ok=True)
    (text_dir / "2607.00001.txt").write_text("Retrieval agents use local retrieval evidence.", encoding="utf-8")
    (text_dir / "2607.00002.txt").write_text("Memory agents reuse preference evidence.", encoding="utf-8")
    (text_dir / "2607.00003.txt").write_text("Planning agents compare task evidence.", encoding="utf-8")
    LocalSearchIndex(data_dir / "search_index").build(text_dir / "2607.00001.txt", "2607.00001")
    return config_path, data_dir


def _sample_paper(arxiv_id: str, title: str) -> Paper:
    return Paper(
        arxiv_id=arxiv_id,
        title=title,
        authors=["Alice"],
        abstract=f"Abstract for {title}.",
        arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
        source_email_id="sample",
        ingested_at="2026-07-02T08:00:00+08:00",
    )


def _write_recommendation_json(path: Path, date: str) -> None:
    path.write_text(
        """
{
  "date": "%s",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2607.00001",
      "title": "Retrieval Agents",
      "recommendation_level": "high",
      "reason": "Matches preference."
    },
    {
      "rank": 2,
      "arxiv_id": "2607.00002",
      "title": "Memory Agents",
      "recommendation_level": "medium",
      "reason": "Useful follow-up."
    }
  ]
}
"""
        % date,
        encoding="utf-8",
    )
