from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

import httpx
import typer
import yaml

from paper_pilot.config import AppConfig, load_config
from paper_pilot.email_sources.imap_source import ImapEmailSource, LoadedEmail
from paper_pilot.email_sources.manual_source import ManualEmailSource
from paper_pilot.integration.errors import IntegrationError
from paper_pilot.integration.exporter import IntegrationExporter
from paper_pilot.integration.lifecycle import refresh_integration_safely
from paper_pilot.llm_client import LLMClient
from paper_pilot.memory.feedback import FeedbackStore
from paper_pilot.memory.preference import PreferenceMemory
from paper_pilot.papers.fetcher import download_pdf
from paper_pilot.papers.models import Paper
from paper_pilot.papers.pdf_text import extract_pdf_text
from paper_pilot.papers.store import PaperStore
from paper_pilot.parsing.arxiv_email import parse_arxiv_email
from paper_pilot.qa.answerer import PaperAnswerer
from paper_pilot.qa.web_search import search_web
from paper_pilot.reading_state import ReadingStateItem, ReadingStateStore
from paper_pilot.recommendation.recommender import PaperRecommender, validate_recommendation_payload
from paper_pilot.retriever.file_search import FileSearchRetriever
from paper_pilot.retriever.local_index import IndexedFileSearchRetriever, LocalSearchIndex

app = typer.Typer(help="Paper Pilot, 本地 arXiv 论文推荐和总结 CLI.")


class ChatClient(Protocol):
    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        ...


@dataclass
class SummarizeDependencies:
    llm: ChatClient
    download_pdf: Callable[[str, str | Path], Path]
    extract_pdf_text: Callable[[str | Path, str | Path | None], str]


@dataclass(frozen=True)
class SummarizeBatchResult:
    succeeded: list[str]
    skipped: list[str]
    failed: dict[str, str]
    summary_paths: dict[str, Path] = field(default_factory=dict)


@dataclass(frozen=True)
class IndexBuildResult:
    built: dict[str, Path]
    skipped: dict[str, str]


DAILY_AUTOMATION_STEPS = {"ingest", "recommend", "status", "index", "report"}
DEFAULT_IMAP_MAIL_LIMIT = 50


def _fail(message: str, prefix: str | None = None) -> None:
    text = f"{prefix}: {message}" if prefix else message
    typer.echo(text, err=True)
    raise typer.Exit(1)


@app.command()
def init(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    data_dir: Path = typer.Option(Path("data"), "--data-dir", help="数据目录."),
    memory_dir: Path = typer.Option(Path("memory"), "--memory-dir", help="记忆目录."),
) -> None:
    data_dirs = [
        data_dir / "emails" / "raw",
        data_dir / "emails" / "parsed",
        data_dir / "papers" / "items",
        data_dir / "papers" / "by_date",
        data_dir / "pdfs",
        data_dir / "texts",
        data_dir / "search_index",
        data_dir / "summaries",
        data_dir / "recommendations",
        data_dir / "reading_state",
        data_dir / "reports",
    ]
    for directory in data_dirs:
        directory.mkdir(parents=True, exist_ok=True)
    PreferenceMemory(memory_dir).ensure_exists()
    if not config.exists():
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(
            yaml.safe_dump(_default_config(data_dir, memory_dir), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    env_path = Path(".env")
    if not env_path.exists():
        env_path.write_text("PAPER_PILOT_API_KEY=\nPAPER_PILOT_EMAIL_PASSWORD=\n", encoding="utf-8")
    typer.echo(f"初始化完成: {config}")


@app.command()
def ingest(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    source: str = typer.Option("manual", "--source", help="manual 或 imap."),
    file: Path | None = typer.Option(None, "--file", help="手动邮件文本路径."),
    date: str | None = typer.Option(None, "--date", help="保存日期. IMAP 来源会同时按邮件日期筛选."),
    limit: int | None = typer.Option(None, "--limit", help="最多导入论文数量. 不提供时导入筛选到的全部论文."),
    mail_limit: int = typer.Option(DEFAULT_IMAP_MAIL_LIMIT, "--mail-limit", help="IMAP 最多检查最近邮件数量."),
) -> None:
    cfg = load_config(config)
    actual_date = date or _today()
    try:
        paper_count = ingest_for_date(cfg, actual_date, source, file, limit, mail_limit)
    except (ValueError, OSError, RuntimeError) as exc:
        _fail(str(exc), "读取邮件失败")
    typer.echo(f"解析并保存 {paper_count} 篇论文: {actual_date}")


@app.command()
def mailboxes(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
) -> None:
    cfg = load_config(config)
    source = ImapEmailSource(
        host=cfg.email.imap_host,
        port=cfg.email.imap_port,
        username=cfg.email.username,
        password=cfg.email.password,
        mailbox=cfg.email.mailbox,
        sender_hint=cfg.email.arxiv_sender_hint,
    )
    try:
        for mailbox in source.list_mailboxes():
            typer.echo(mailbox)
    except (ValueError, OSError, RuntimeError) as exc:
        _fail(str(exc), "读取 IMAP 文件夹失败")


@app.command("list")
def list_papers(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str = typer.Option(..., "--date", help="论文日期."),
) -> None:
    papers = PaperStore(load_config(config).storage.data_dir).load_by_date(date)
    if not papers:
        typer.echo("没有找到论文.")
        return
    for paper in papers:
        typer.echo(f"{paper.arxiv_id} | {paper.title}")


@app.command()
def recommend(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str = typer.Option(..., "--date", help="论文日期."),
) -> None:
    cfg = load_config(config)
    try:
        output = _recommend_for_date(cfg, date)
        sync_reading_state_from_recommendations(cfg, date)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        _fail(str(exc), "推荐生成失败")
    refresh_integration_safely(cfg.storage.data_dir, date, "recommend")
    typer.echo(f"推荐已生成: {output}")
    typer.echo(f"结构化 JSON: {output.with_suffix('.json')}")


@app.command()
def status(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str = typer.Option(..., "--date", help="论文日期."),
) -> None:
    cfg = load_config(config)
    for line in reading_status_lines(cfg, date):
        typer.echo(line)


@app.command("export-integration")
def export_integration(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="重建指定日期及对应 ISO Week."),
    week: str | None = typer.Option(None, "--week", help="重建指定 ISO Week."),
) -> None:
    if (date is None) == (week is None):
        _fail("--date 和 --week 必须且只能提供一个.", "Integration 导出失败")
    try:
        exporter = IntegrationExporter(load_config(config).storage.data_dir)
        result = exporter.export_date(date) if date is not None else exporter.export_week(week or "")
    except (IntegrationError, OSError, ValueError, yaml.YAMLError) as exc:
        _fail(str(exc), "Integration 导出失败")
    if result.daily_path is not None:
        typer.echo(f"Integration Daily Snapshot: {result.daily_path}")
    if result.weekly_path is not None:
        typer.echo(f"Integration Weekly Snapshot: {result.weekly_path}")
    typer.echo(f"Integration Manifest: {result.manifest_path}")


@app.command()
def daily(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="论文日期. 不提供时使用 automation 默认日期策略."),
    steps: str | None = typer.Option(
        None,
        "--steps",
        help="逗号分隔的自动化步骤: ingest,recommend,status,index,report.",
    ),
    source: str = typer.Option("manual", "--source", help="ingest 步骤使用的来源: manual 或 imap."),
    file: Path | None = typer.Option(None, "--file", help="ingest manual 来源的邮件文本路径."),
    limit: int | None = typer.Option(None, "--limit", help="ingest 步骤最多导入论文数量."),
    mail_limit: int = typer.Option(DEFAULT_IMAP_MAIL_LIMIT, "--mail-limit", help="ingest imap 来源最多检查最近邮件数量."),
    skip_existing_recommendation: bool = typer.Option(
        False,
        "--skip-existing-recommendation",
        help="recommend 步骤发现推荐 Markdown 和 JSON 已存在时跳过生成.",
    ),
    force_recommend: bool = typer.Option(
        False,
        "--force-recommend",
        help="recommend 步骤即使推荐文件已存在也重新生成.",
    ),
    force_index: bool = typer.Option(
        False,
        "--force-index",
        help="index 步骤即使索引已存在也重新构建.",
    ),
) -> None:
    cfg = load_config(config)
    try:
        actual_date = resolve_daily_date(cfg, date)
        selected_steps = parse_daily_steps(steps or cfg.automation.daily_steps, actual_date)
        run_daily_steps(
            cfg,
            actual_date,
            selected_steps,
            source,
            file,
            limit,
            mail_limit,
            skip_existing_recommendation=skip_existing_recommendation,
            force_recommend=force_recommend,
            force_index=force_index,
        )
    except (ValueError, OSError, RuntimeError, json.JSONDecodeError, typer.BadParameter) as exc:
        _fail(str(exc), "每日准备失败")


@app.command()
def doctor(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="检查指定日期的数据完整性."),
) -> None:
    try:
        lines = doctor_lines(config, date)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        typer.echo("Status: ERROR", err=True)
        typer.echo(f"配置读取失败: {exc}", err=True)
        raise typer.Exit(1) from exc
    for line in lines:
        typer.echo(line)


@app.command()
def summarize(
    arxiv_ids: list[str] = typer.Argument(..., help="一个或多个 arXiv ID."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    force: bool = typer.Option(False, "--force", help="已存在总结时重新生成."),
) -> None:
    cfg = load_config(config)
    result = summarize_many(cfg, arxiv_ids, force=force)
    _print_summarize_result(result)
    if result.failed:
        raise typer.Exit(1)


@app.command("index")
def index_papers(
    arxiv_ids: list[str] | None = typer.Argument(None, help="一个或多个 arXiv ID."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="按论文日期构建索引."),
    force_index: bool = typer.Option(False, "--force-index", help="索引已存在时重新构建."),
) -> None:
    cfg = load_config(config)
    selected_ids = list(arxiv_ids or [])
    if date is not None:
        papers = PaperStore(cfg.storage.data_dir).load_by_date(date)
        if not papers:
            _fail(f"{date} 没有论文. 请先运行 ingest.")
        for paper in papers:
            if paper.arxiv_id not in selected_ids:
                selected_ids.append(paper.arxiv_id)
    if not selected_ids:
        _fail("请提供 arXiv ID 或 --date.")

    result = build_search_indexes(cfg, selected_ids, force=force_index)
    for arxiv_id, index_path in result.built.items():
        typer.echo(f"索引已生成: {arxiv_id} | {index_path}")
    for arxiv_id, reason in result.skipped.items():
        typer.echo(f"索引跳过: {arxiv_id} | {reason}", err=True)
    if not result.built and _has_index_failures(result):
        raise typer.Exit(1)


@app.command()
def review(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str = typer.Option(..., "--date", help="论文日期."),
    force: bool = typer.Option(False, "--force", help="已存在总结时重新生成."),
    select: str | None = typer.Option(None, "--select", help="Non-interactive selection."),
    yes: bool = typer.Option(False, "--yes", help="Confirm non-interactive review."),
) -> None:
    cfg = load_config(config)
    store = PaperStore(cfg.storage.data_dir)
    papers = store.load_by_date(date)
    if not papers:
        _fail(f"{date} 没有论文. 请先运行 ingest.")

    recommendation_json = cfg.storage.data_dir / "recommendations" / f"{date}.json"
    if not recommendation_json.exists():
        typer.echo("没有找到当天推荐文件, 正在自动生成推荐.")
        try:
            _recommend_for_date(cfg, date)
        except ValueError as exc:
            _fail(str(exc), "推荐生成失败")

    try:
        payload = _load_recommendation_payload(recommendation_json)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        _fail(str(exc), "推荐 JSON 读取失败")

    items = payload["items"]
    state_store = ReadingStateStore(cfg.storage.data_dir)
    state_store.upsert_recommended(date, items)
    _print_recommendation_items(items)
    if select is not None:
        if not yes:
            _fail("review --select 需要同时传入 --yes 才会非交互执行.")
        try:
            selected_ids = parse_review_selection(select, items)
        except ValueError as exc:
            _fail(str(exc), "review 选择失败")
    else:
        selected_ids = prompt_review_selection(items)
    if not selected_ids:
        refresh_integration_safely(cfg.storage.data_dir, date, "review-no-selection")
        typer.echo("未选择论文, review 结束.")
        return

    unselected = [str(item["arxiv_id"]) for item in items if str(item["arxiv_id"]) not in selected_ids]
    state_store.mark_selected(date, selected_ids)
    state_store.mark_skipped(date, unselected)
    result = summarize_many(cfg, selected_ids, force=force)
    _print_summarize_result(result)
    state_store.mark_summarized(date, result.succeeded + result.skipped)

    if select is not None:
        refresh_integration_safely(cfg.storage.data_dir, date, "review")
        if result.failed:
            raise typer.Exit(1)
        return

    feedback_ids: list[str] = []
    for arxiv_id in selected_ids:
        note = typer.prompt(f"如需记录反馈请输入内容 ({arxiv_id}), 直接回车跳过", default="")
        if note.strip():
            _record_feedback(cfg, arxiv_id, note.strip())
            feedback_ids.append(arxiv_id)
    if feedback_ids:
        state_store.mark_feedback_added(date, feedback_ids)

    refresh_integration_safely(cfg.storage.data_dir, date, "review")
    if result.failed:
        raise typer.Exit(1)


@app.command()
def ask(
    arxiv_id: str = typer.Argument(..., help="arXiv ID."),
    question: str = typer.Argument(..., help="问题内容."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    web: bool = typer.Option(False, "--web", help="启用联网检索."),
) -> None:
    cfg = load_config(config)
    text_path = cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt"
    if not text_path.exists():
        _fail(f"未找到本地论文正文: {arxiv_id}. 请先运行 summarize.")
    web_lines: list[str] = []
    if web or cfg.features.web_search:
        try:
            web_lines = [result.to_prompt_line() for result in search_web(f"{arxiv_id} {question}", limit=5)]
        except (ValueError, RuntimeError, httpx.HTTPError) as exc:
            web_lines = [f"联网检索失败: {exc}"]
    answer = PaperAnswerer(_llm(cfg, "ask"), _search_retriever(cfg)).answer(text_path, question, web_lines)
    typer.echo(answer)


@app.command("ask-date")
def ask_date(
    question: str = typer.Argument(..., help="问题内容."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str = typer.Option(..., "--date", help="论文日期."),
    select: str | None = typer.Option(None, "--select", help="按推荐等级, 状态, 编号或 arXiv ID 筛选论文."),
    web: bool = typer.Option(False, "--web", help="启用联网检索."),
) -> None:
    cfg = load_config(config)
    papers = PaperStore(cfg.storage.data_dir).load_by_date(date)
    if not papers:
        _fail(f"{date} 没有论文. 请先运行 ingest.")
    if select is not None:
        try:
            selected_ids = select_papers_for_date(cfg, date, papers, select)
        except ValueError as exc:
            _fail(str(exc), "ask-date 选择失败")
        papers = [paper for paper in papers if paper.arxiv_id in selected_ids]
        if not papers:
            _fail(f"{date} 没有匹配 --select 的论文: {select}")

    text_paths = _text_paths_for_papers(cfg, papers)
    if not text_paths:
        _fail(f"{date} 没有可检索的本地论文正文. 请先运行 summarize.")

    web_lines: list[str] = []
    if web or cfg.features.web_search:
        try:
            web_lines = [result.to_prompt_line() for result in search_web(f"{date} {question}", limit=5)]
        except (ValueError, RuntimeError, httpx.HTTPError) as exc:
            web_lines = [f"联网检索失败: {exc}"]
    answer = PaperAnswerer(_llm(cfg, "ask"), _search_retriever(cfg)).answer_many(text_paths, question, web_lines)
    typer.echo(answer)


@app.command()
def compare(
    arxiv_ids: list[str] | None = typer.Argument(None, help="两个或多个 arXiv ID."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="按论文日期选择对比范围."),
    select: str | None = typer.Option(None, "--select", help="按推荐等级, 状态, 编号或 arXiv ID 筛选论文."),
) -> None:
    cfg = load_config(config)
    selected_ids = list(arxiv_ids or [])
    if date is not None:
        papers = PaperStore(cfg.storage.data_dir).load_by_date(date)
        if not papers:
            _fail(f"{date} 没有论文. 请先运行 ingest.")
        try:
            selected_ids = select_papers_for_date(cfg, date, papers, select or "")
        except ValueError as exc:
            _fail(str(exc), "compare 选择失败")
    if len(selected_ids) < 2:
        _fail("compare 至少需要两篇论文. 请提供 arXiv ID 或 --date + --select.")

    text_paths: list[Path] = []
    missing_text_ids: list[str] = []
    for arxiv_id in selected_ids:
        text_path = cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt"
        if text_path.exists():
            text_paths.append(text_path)
        else:
            missing_text_ids.append(arxiv_id)
    if missing_text_ids:
        _fail(f"缺少本地正文: {', '.join(missing_text_ids)}. 请先运行 summarize.")

    answer = PaperAnswerer(_llm(cfg, "ask"), _search_retriever(cfg)).answer_many(
        text_paths,
        _compare_question(selected_ids),
        web_results=[],
        chunks_per_file=4,
        limit=12,
    )
    typer.echo(answer)


@app.command()
def feedback(
    arxiv_id: str = typer.Argument(..., help="arXiv ID."),
    note: str = typer.Option(..., "--note", help="反馈内容."),
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    dry_run: bool = typer.Option(False, "--dry-run", help="只预览反馈和偏好更新输入, 不写入文件."),
) -> None:
    try:
        cfg = load_config(config)
        if dry_run:
            for line in feedback_dry_run_lines(cfg, arxiv_id, note):
                typer.echo(line)
            return
        _record_feedback(cfg, arxiv_id, note)
    except (ValueError, OSError, RuntimeError, yaml.YAMLError) as exc:
        _fail(str(exc), "反馈处理失败")


@app.command("feedback-status")
def feedback_status(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    limit: int = typer.Option(5, "--limit", help="最近反馈条数."),
) -> None:
    try:
        cfg = load_config(config)
        lines = feedback_status_lines(cfg, limit)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        _fail(str(exc), "反馈状态读取失败")
    for line in lines:
        typer.echo(line)


def summarize_many(
    cfg: AppConfig,
    arxiv_ids: list[str],
    force: bool = False,
    deps: SummarizeDependencies | None = None,
) -> SummarizeBatchResult:
    actual_deps = deps or SummarizeDependencies(
        llm=_llm(cfg, "summarize"),
        download_pdf=download_pdf,
        extract_pdf_text=extract_pdf_text,
    )
    store = PaperStore(cfg.storage.data_dir)
    succeeded: list[str] = []
    skipped: list[str] = []
    failed: dict[str, str] = {}
    summary_paths: dict[str, Path] = {}
    for arxiv_id in arxiv_ids:
        paper = store.get(arxiv_id)
        if paper is None:
            failed[arxiv_id] = f"未找到论文: {arxiv_id}"
            continue
        summary_path = cfg.storage.data_dir / "summaries" / f"{_safe_id(arxiv_id)}.md"
        if summary_path.exists() and not force:
            skipped.append(arxiv_id)
            summary_paths[arxiv_id] = summary_path
            continue
        try:
            pdf_path = cfg.storage.data_dir / "pdfs" / f"{_safe_id(arxiv_id)}.pdf"
            text_path = cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt"
            if not pdf_path.exists():
                try:
                    actual_deps.download_pdf(paper.pdf_url, pdf_path)
                except (ValueError, RuntimeError, OSError, httpx.HTTPError) as exc:
                    raise RuntimeError(_pdf_download_failure_message(arxiv_id, paper.pdf_url, exc)) from exc
            text = actual_deps.extract_pdf_text(pdf_path, text_path)
            response = actual_deps.llm.chat(
                _prompt("summarize.md"),
                (
                    f"# 用户偏好\n\n{PreferenceMemory(cfg.storage.memory_dir).read()}\n\n"
                    f"# 论文元数据\n\n{paper.title}\n{paper.abstract}\n\n"
                    f"# 论文正文\n\n{text[:60000]}"
                ),
            )
            summary_path.parent.mkdir(parents=True, exist_ok=True)
            summary_path.write_text(f"# {paper.title}\n\n{response.strip()}\n", encoding="utf-8")
            succeeded.append(arxiv_id)
            summary_paths[arxiv_id] = summary_path
        except (ValueError, RuntimeError, OSError, httpx.HTTPError) as exc:
            failed[arxiv_id] = str(exc)
    return SummarizeBatchResult(succeeded=succeeded, skipped=skipped, failed=failed, summary_paths=summary_paths)


def build_search_indexes(cfg: AppConfig, arxiv_ids: list[str], force: bool = False) -> IndexBuildResult:
    index = LocalSearchIndex(cfg.storage.data_dir / "search_index")
    built: dict[str, Path] = {}
    skipped: dict[str, str] = {}
    for arxiv_id in arxiv_ids:
        text_path = cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt"
        if not text_path.exists():
            skipped[arxiv_id] = f"未找到本地正文, 请先运行 summarize: {arxiv_id}"
            continue
        index_path = index.index_path(arxiv_id)
        if index_path.exists() and not force:
            skipped[arxiv_id] = "索引已存在, 如需重建请传入 --force-index"
            continue
        built[arxiv_id] = index.build(text_path, arxiv_id)
    return IndexBuildResult(built=built, skipped=skipped)


def ingest_for_date(
    cfg: AppConfig,
    date: str,
    source: str,
    file: Path | None,
    limit: int | None,
    mail_limit: int = DEFAULT_IMAP_MAIL_LIMIT,
) -> int:
    if limit is not None and limit < 1:
        raise ValueError("--limit 必须大于 0.")
    if mail_limit < 1:
        raise ValueError("--mail-limit 必须大于 0.")
    raw_emails = _load_emails(cfg, source, file, mail_limit, target_date=date)
    all_papers = []
    raw_dir = cfg.storage.data_dir / "emails" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for raw_email in raw_emails:
        raw_path = raw_dir / f"{date}-{raw_email.message_id}.txt"
        raw_path.write_text(raw_email.body, encoding="utf-8")
        all_papers.extend(parse_arxiv_email(raw_email.body, source_email_id=raw_email.message_id))
    if limit is not None:
        all_papers = all_papers[:limit]
    PaperStore(cfg.storage.data_dir).save_many(all_papers, date)
    return len(all_papers)


def resolve_daily_date(cfg: AppConfig, date: str | None) -> str:
    if date:
        return date
    strategy = cfg.automation.date_strategy.strip().lower()
    if strategy == "configured":
        if cfg.automation.default_date:
            return cfg.automation.default_date
        raise ValueError("automation.date_strategy=configured 需要配置 automation.default_date.")
    if strategy == "today":
        return _today()
    if strategy == "required":
        raise ValueError("请提供 --date 或配置 automation.default_date.")
    raise ValueError(f"未知 automation.date_strategy: {cfg.automation.date_strategy}")


def parse_daily_steps(raw_steps: str, date: str) -> list[str]:
    tokens = [token.strip().lower() for token in raw_steps.split(",") if token.strip()]
    if tokens == ["all"]:
        tokens = ["ingest", "recommend", "status", "index", "report"]
    if not tokens:
        raise ValueError("请至少提供一个 daily 步骤.")
    selected: list[str] = []
    for token in tokens:
        if token == "review":
            raise ValueError(
                f"daily 不会自动运行交互式 review. 请手动运行: paper-pilot review --date {date}"
            )
        if token not in DAILY_AUTOMATION_STEPS:
            raise ValueError(f"未知 daily 步骤: {token}")
        if token not in selected:
            selected.append(token)
    return selected


def run_daily_steps(
    cfg: AppConfig,
    date: str,
    steps: list[str],
    source: str,
    file: Path | None,
    limit: int | None,
    mail_limit: int,
    skip_existing_recommendation: bool = False,
    force_recommend: bool = False,
    force_index: bool = False,
) -> None:
    if skip_existing_recommendation and force_recommend:
        raise ValueError("--skip-existing-recommendation 和 --force-recommend 不能同时使用.")
    typer.echo(f"每日准备日期: {date}")
    for step in steps:
        if step == "ingest":
            paper_count = ingest_for_date(cfg, date, source, file, limit, mail_limit)
            typer.echo(f"导入完成: {paper_count} 篇论文")
        elif step == "recommend":
            recommendation_path = _recommendation_markdown_path(cfg, date)
            if (
                skip_existing_recommendation
                and not force_recommend
                and _recommendation_artifacts_exist(cfg, date)
            ):
                typer.echo(f"推荐已存在, 跳过: {recommendation_path}")
                typer.echo(f"结构化 JSON: {recommendation_path.with_suffix('.json')}")
            else:
                recommendation_path = _recommend_for_date(cfg, date)
                typer.echo(f"推荐已生成: {recommendation_path}")
                typer.echo(f"结构化 JSON: {recommendation_path.with_suffix('.json')}")
            state_path = sync_reading_state_from_recommendations(cfg, date)
            if state_path is not None:
                typer.echo(f"reading state 已准备: {state_path}")
        elif step == "status":
            sync_reading_state_from_recommendations(cfg, date)
            for line in reading_status_lines(cfg, date):
                typer.echo(line)
        elif step == "index":
            papers = PaperStore(cfg.storage.data_dir).load_by_date(date)
            if not papers:
                raise ValueError(f"{date} 没有论文. 请先运行 ingest.")
            result = build_search_indexes(cfg, [paper.arxiv_id for paper in papers], force=force_index)
            print_index_result(result)
        elif step == "report":
            sync_reading_state_from_recommendations(cfg, date)
            report_path = generate_daily_report(cfg, date)
            typer.echo(f"每日报告已生成: {report_path}")
    refresh_integration_safely(cfg.storage.data_dir, date, "daily")
    typer.echo(f"Next semi-automatic review: paper-pilot review --date {date} --select high --yes")
    typer.echo("每日准备完成.")


def sync_reading_state_from_recommendations(cfg: AppConfig, date: str) -> Path | None:
    recommendation_json = _recommendation_json_path(cfg, date)
    if not recommendation_json.exists():
        return None
    payload = _load_recommendation_payload(recommendation_json)
    return ReadingStateStore(cfg.storage.data_dir).upsert_recommended(date, list(payload["items"]))


def reading_status_lines(cfg: AppConfig, date: str) -> list[str]:
    state_path = cfg.storage.data_dir / "reading_state" / f"{date}.json"
    if not state_path.exists():
        return [
            f"没有找到 {date} 的 reading state. 请先运行:",
            f"paper-pilot recommend --date {date}",
            f"paper-pilot review --date {date}",
            f"paper-pilot review --date {date} --select high --yes",
        ]

    items = list(ReadingStateStore(cfg.storage.data_dir).load(date).values())
    recommended_items = [item for item in items if item.recommended]
    selected_count = sum(1 for item in items if item.selected)
    summarized_count = sum(1 for item in items if item.summarized)
    skipped_count = sum(1 for item in items if item.skipped)
    feedback_count = sum(1 for item in items if item.feedback_added)
    pending_items = sorted(
        [item for item in recommended_items if not item.summarized and not item.skipped],
        key=lambda item: item.arxiv_id,
    )

    lines = [
        f"{date} 阅读状态",
        f"推荐总数: {len(recommended_items)}",
        f"已选择数量: {selected_count}",
        f"已总结数量: {summarized_count}",
        f"已跳过数量: {skipped_count}",
        f"已反馈数量: {feedback_count}",
        "未读/未处理推荐:",
    ]
    if not pending_items:
        lines.append("无")
        return lines
    lines.extend(f"- {item.arxiv_id} | {item.title}" for item in pending_items)
    return lines


def doctor_lines(config_path: Path, date: str | None = None) -> list[str]:
    config_exists = config_path.exists()
    env_path = _env_path_for_config(config_path)
    api_key_present = _secret_present("PAPER_PILOT_API_KEY", env_path)
    email_password_present = _secret_present("PAPER_PILOT_EMAIL_PASSWORD", env_path)
    cfg = load_config(config_path)
    suggestions: list[str] = []
    has_error = not config_exists
    has_warning = False
    if not config_exists:
        suggestions.append("paper-pilot init")
    required_dirs = [
        cfg.storage.data_dir,
        cfg.storage.memory_dir,
        cfg.storage.data_dir / "papers" / "by_date",
        cfg.storage.data_dir / "recommendations",
        cfg.storage.data_dir / "reading_state",
        cfg.storage.data_dir / "summaries",
        cfg.storage.data_dir / "texts",
        cfg.storage.data_dir / "search_index",
        cfg.storage.data_dir / "reports",
    ]
    if any(not directory.exists() for directory in required_dirs):
        has_error = True

    lines = [
        "Paper Pilot Doctor",
        f"Status: {_doctor_status_label(has_error, has_warning)}",
        "",
        "## 基础检查",
        "",
        f"配置文件: {_exists_label(config_exists)} | {config_path}",
        f".env: {_exists_label(env_path.exists())} | {env_path}",
        f"PAPER_PILOT_API_KEY: {_presence_label(api_key_present)}",
        f"PAPER_PILOT_EMAIL_PASSWORD: {_presence_label(email_password_present)}",
        f"data_dir: {_exists_label(cfg.storage.data_dir.exists())} | {cfg.storage.data_dir}",
        f"memory_dir: {_exists_label(cfg.storage.memory_dir.exists())} | {cfg.storage.memory_dir}",
        f"papers/by_date: {_exists_label((cfg.storage.data_dir / 'papers' / 'by_date').exists())}",
        f"recommendations: {_exists_label((cfg.storage.data_dir / 'recommendations').exists())}",
        f"reading_state: {_exists_label((cfg.storage.data_dir / 'reading_state').exists())}",
        f"summaries: {_exists_label((cfg.storage.data_dir / 'summaries').exists())}",
        f"texts: {_exists_label((cfg.storage.data_dir / 'texts').exists())}",
        f"search_index: {_exists_label((cfg.storage.data_dir / 'search_index').exists())}",
        f"reports: {_exists_label((cfg.storage.data_dir / 'reports').exists())}",
    ]

    if not cfg.storage.data_dir.exists() or not cfg.storage.memory_dir.exists():
        suggestions.append("paper-pilot init")

    if date is not None:
        date_lines, date_suggestions = _doctor_date_lines(cfg, date)
        date_error, date_warning = _doctor_date_status(cfg, date)
        has_error = has_error or date_error
        has_warning = has_warning or date_warning
        lines[1] = f"Status: {_doctor_status_label(has_error, has_warning)}"
        lines.extend(date_lines)
        suggestions.extend(date_suggestions)

    lines.extend(["", "## 下一步建议", ""])
    unique_suggestions = _unique_strings(suggestions)
    if unique_suggestions:
        lines.extend(f"- {suggestion}" for suggestion in unique_suggestions)
    else:
        lines.append("- 当前本地检查未发现必须处理的问题.")
    return lines


def _doctor_date_lines(cfg: AppConfig, date: str) -> tuple[list[str], list[str]]:
    suggestions: list[str] = []
    store = PaperStore(cfg.storage.data_dir)
    papers_path = cfg.storage.data_dir / "papers" / "by_date" / f"{date}.json"
    papers = store.load_by_date(date) if papers_path.exists() else []
    paper_ids = [paper.arxiv_id for paper in papers]

    lines = ["", "## 日期数据", "", f"日期: {date}"]
    if papers_path.exists():
        lines.append(f"论文列表: 存在, {len(papers)} 篇 | {papers_path}")
    else:
        lines.append(f"论文列表: 缺失 | {papers_path}")
        suggestions.append(f"paper-pilot ingest --source imap --date {date}")

    recommendation_json = _recommendation_json_path(cfg, date)
    if recommendation_json.exists():
        try:
            recommendation_items = _recommendation_items_for_date(cfg, date)
            lines.append(f"推荐 JSON: 存在, {len(recommendation_items)} 条 | {recommendation_json}")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            lines.append(f"推荐 JSON: 读取失败 | {exc}")
            suggestions.append(f"paper-pilot recommend --date {date}")
    else:
        lines.append(f"推荐 JSON: 缺失 | {recommendation_json}")
        suggestions.append(f"paper-pilot recommend --date {date}")

    recommendation_markdown = _recommendation_markdown_path(cfg, date)
    lines.append(f"推荐 Markdown: {_exists_label(recommendation_markdown.exists())} | {recommendation_markdown}")

    state_path = cfg.storage.data_dir / "reading_state" / f"{date}.json"
    if state_path.exists():
        state_items = list(ReadingStateStore(cfg.storage.data_dir).load(date).values())
        lines.append(f"reading state: 存在, {len(state_items)} 条 | {state_path}")
    else:
        lines.append(f"reading state: 缺失 | {state_path}")
        suggestions.append(f"paper-pilot recommend --date {date}")

    text_count, missing_text_ids = _doctor_count_files(cfg, paper_ids, "texts", ".txt")
    summary_count, missing_summary_ids = _doctor_count_files(cfg, paper_ids, "summaries", ".md")
    index_count, missing_index_ids = _doctor_count_files(cfg, paper_ids, "search_index", ".json")
    lines.append(f"正文: {text_count}/{len(paper_ids)} 已存在")
    lines.append(f"总结: {summary_count}/{len(paper_ids)} 已存在")
    lines.append(f"索引: {index_count}/{len(paper_ids)} 已存在")

    if missing_text_ids:
        suggestions.append(f"paper-pilot summarize {' '.join(missing_text_ids)}")
    existing_text_without_index = [
        arxiv_id
        for arxiv_id in missing_index_ids
        if (cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt").exists()
    ]
    if existing_text_without_index:
        suggestions.append(f"paper-pilot index {' '.join(existing_text_without_index)}")
    elif paper_ids and missing_index_ids:
        suggestions.append(f"paper-pilot index --date {date}")
    if missing_summary_ids and not missing_text_ids:
        suggestions.append(f"paper-pilot summarize {' '.join(missing_summary_ids)}")

    report_path = cfg.storage.data_dir / "reports" / f"{date}.md"
    if report_path.exists():
        lines.append(f"报告: 存在 | {report_path}")
    else:
        lines.append(f"报告: 缺失 | {report_path}")
        suggestions.append(f"paper-pilot daily --date {date} --steps report")

    return lines, suggestions


def _doctor_status_label(has_error: bool, has_warning: bool) -> str:
    if has_error:
        return "ERROR"
    if has_warning:
        return "WARN"
    return "OK"


def _doctor_date_status(cfg: AppConfig, date: str) -> tuple[bool, bool]:
    papers_path = cfg.storage.data_dir / "papers" / "by_date" / f"{date}.json"
    if not papers_path.exists():
        return True, True

    papers = PaperStore(cfg.storage.data_dir).load_by_date(date)
    paper_ids = [paper.arxiv_id for paper in papers]
    has_warning = False

    recommendation_json = _recommendation_json_path(cfg, date)
    if recommendation_json.exists():
        try:
            _recommendation_items_for_date(cfg, date)
        except (OSError, json.JSONDecodeError, ValueError):
            has_warning = True
    else:
        has_warning = True

    if not _recommendation_markdown_path(cfg, date).exists():
        has_warning = True
    if not (cfg.storage.data_dir / "reading_state" / f"{date}.json").exists():
        has_warning = True
    if not (cfg.storage.data_dir / "reports" / f"{date}.md").exists():
        has_warning = True

    for directory, suffix in [("texts", ".txt"), ("summaries", ".md"), ("search_index", ".json")]:
        _count, missing = _doctor_count_files(cfg, paper_ids, directory, suffix)
        if missing:
            has_warning = True
    return False, has_warning


def _doctor_count_files(cfg: AppConfig, arxiv_ids: list[str], directory: str, suffix: str) -> tuple[int, list[str]]:
    missing: list[str] = []
    for arxiv_id in arxiv_ids:
        path = cfg.storage.data_dir / directory / f"{_safe_id(arxiv_id)}{suffix}"
        if not path.exists():
            missing.append(arxiv_id)
    return len(arxiv_ids) - len(missing), missing


def _env_path_for_config(config_path: Path) -> Path:
    if config_path.parent == Path("."):
        return Path(".env")
    return config_path.parent / ".env"


def _exists_label(exists: bool) -> str:
    return "存在" if exists else "缺失"


def _presence_label(is_present: bool) -> str:
    return "已设置" if is_present else "缺失"


def _secret_present(name: str, env_path: Path) -> bool:
    if os.getenv(name):
        return True
    if not env_path.exists():
        return False
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == name and value.strip():
            return True
    return False


def _unique_strings(values: list[str]) -> list[str]:
    unique: list[str] = []
    for value in values:
        if value not in unique:
            unique.append(value)
    return unique


def generate_daily_report(cfg: AppConfig, date: str) -> Path:
    store = PaperStore(cfg.storage.data_dir)
    papers = store.load_by_date(date)
    state_items = list(ReadingStateStore(cfg.storage.data_dir).load(date).values())
    recommendation_items = _recommendation_items_for_date(cfg, date)
    title_by_id = _title_by_id(papers, recommendation_items, state_items)
    summarized_ids = _summarized_ids(cfg, papers, state_items)
    indexed_ids = _indexed_ids(cfg, papers)
    source_recommendations = _source_recommendation_items(recommendation_items, state_items)
    level_counts = _recommendation_level_counts(source_recommendations)
    recommended_without_text_ids = _recommended_without_text_ids(cfg, source_recommendations, papers)
    text_without_index_ids = _text_without_index_ids(cfg, papers)
    summarized_without_feedback_ids = _summarized_without_feedback_ids(summarized_ids, state_items)
    skipped_ids = {item.arxiv_id for item in state_items if item.skipped}
    pending_items = _pending_recommendation_items(
        recommendation_items,
        state_items,
        summarized_ids,
        skipped_ids,
    )
    selected_count = sum(1 for item in state_items if item.selected)
    feedback_count = sum(1 for item in state_items if item.feedback_added)
    paper_status_lines = _paper_status_lines(
        papers,
        source_recommendations,
        state_items,
        summarized_ids,
        indexed_ids,
        title_by_id,
    )

    lines = [
        f"# {date} 每日阅读报告",
        "",
        "## 概览",
        "",
        f"- 当天论文数量: {len(papers)}",
        f"- 推荐 Markdown: {_existing_path_or_pending(_recommendation_markdown_path(cfg, date))}",
        f"- 推荐 JSON: {_existing_path_or_pending(_recommendation_json_path(cfg, date))}",
        "",
        "## Reading State 摘要",
        "",
        f"- 推荐总数: {max(sum(1 for item in state_items if item.recommended), len(recommendation_items))}",
        f"- 已选择数量: {selected_count}",
        f"- 已总结数量: {len(summarized_ids)}",
        f"- 已跳过数量: {len(skipped_ids)}",
        f"- 已反馈数量: {feedback_count}",
        "",
        "## 推荐等级统计",
        "",
        f"- high: {level_counts['high']}",
        f"- medium: {level_counts['medium']}",
        f"- low: {level_counts['low']}",
        f"- unknown: {level_counts['unknown']}",
        "",
        "## Paper Status Labels",
        "",
        *paper_status_lines,
        "",
        "## 已总结论文",
        "",
        *_format_id_lines(summarized_ids, title_by_id),
        "",
        "## 已建立索引论文",
        "",
        *_format_id_lines(indexed_ids, title_by_id),
        "",
        "## 未处理推荐",
        "",
        *_format_pending_lines(pending_items),
        "",
        "## 推荐但没有正文",
        "",
        *_format_id_command_lines(
            recommended_without_text_ids,
            title_by_id,
            lambda arxiv_id: f"paper-pilot summarize {arxiv_id}",
        ),
        "",
        "## 有正文但没有索引",
        "",
        *_format_id_command_lines(
            text_without_index_ids,
            title_by_id,
            lambda arxiv_id: f"paper-pilot index {arxiv_id}",
        ),
        "",
        "## 已总结但未反馈",
        "",
        *_format_id_command_lines(
            summarized_without_feedback_ids,
            title_by_id,
            lambda arxiv_id: f"paper-pilot review --date {date}",
        ),
        "",
        "## 下一步建议命令",
        "",
        *_format_command_block(
            _daily_report_commands(
                date,
                recommended_without_text_ids,
                text_without_index_ids,
                summarized_ids,
            )
        ),
        "",
    ]
    report_path = cfg.storage.data_dir / "reports" / f"{date}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def print_index_result(result: IndexBuildResult) -> None:
    for arxiv_id, index_path in result.built.items():
        typer.echo(f"索引已生成: {arxiv_id} | {index_path}")
    for arxiv_id, reason in result.skipped.items():
        typer.echo(f"索引跳过: {arxiv_id} | {reason}", err=True)


def parse_review_selection(selection: str, items: list[dict[str, object]]) -> list[str]:
    if not selection.strip():
        return []
    by_id = {str(item["arxiv_id"]): str(item["arxiv_id"]) for item in items}
    by_level: dict[str, list[str]] = {}
    for item in items:
        level = str(item.get("recommendation_level", "")).strip().lower()
        if level:
            by_level.setdefault(level, []).append(str(item["arxiv_id"]))
    selected: list[str] = []
    def append_selected(arxiv_id: str) -> None:
        if arxiv_id not in selected:
            selected.append(arxiv_id)

    for token in [part.strip() for part in selection.split(",") if part.strip()]:
        if token.isdigit():
            index = int(token)
            if index < 1 or index > len(items):
                raise ValueError(f"编号不存在: {token}")
            append_selected(str(items[index - 1]["arxiv_id"]))
        elif token in by_id:
            append_selected(by_id[token])
        elif token.lower() in by_level:
            for arxiv_id in by_level[token.lower()]:
                append_selected(arxiv_id)
        else:
            raise ValueError(f"未找到论文: {token}")
    return selected


def select_papers_for_date(cfg: AppConfig, date: str, papers: list[Paper], selection: str) -> list[str]:
    if not selection.strip():
        return [paper.arxiv_id for paper in papers]

    state_items = ReadingStateStore(cfg.storage.data_dir).load(date)
    recommendation_items = _recommendation_items_for_date(cfg, date)
    selection_items = _selection_items_for_date(papers, recommendation_items)
    paper_ids = {paper.arxiv_id for paper in papers}
    selected: list[str] = []

    def append_selected(arxiv_id: str) -> None:
        if arxiv_id in paper_ids and arxiv_id not in selected:
            selected.append(arxiv_id)

    for token in [part.strip() for part in selection.split(",") if part.strip()]:
        state_ids = _ids_for_state_selection(cfg, token, papers, state_items)
        if state_ids is not None:
            for arxiv_id in state_ids:
                append_selected(arxiv_id)
            continue
        for arxiv_id in parse_review_selection(token, selection_items):
            append_selected(arxiv_id)
    return selected


def _selection_items_for_date(
    papers: list[Paper],
    recommendation_items: list[dict[str, object]],
) -> list[dict[str, object]]:
    by_id = {str(item["arxiv_id"]): dict(item) for item in recommendation_items}
    items: list[dict[str, object]] = []
    for index, paper in enumerate(papers, start=1):
        item = by_id.get(
            paper.arxiv_id,
            {
                "rank": index,
                "arxiv_id": paper.arxiv_id,
                "title": paper.title,
                "recommendation_level": "",
            },
        )
        item["arxiv_id"] = paper.arxiv_id
        item["title"] = str(item.get("title", paper.title))
        items.append(item)
    return items


def _ids_for_state_selection(
    cfg: AppConfig,
    token: str,
    papers: list[Paper],
    state_items: dict[str, ReadingStateItem],
) -> list[str] | None:
    normalized = token.strip().lower()
    valid_tokens = {"recommended", "selected", "summarized", "indexed", "feedback", "skipped"}
    if normalized not in valid_tokens:
        return None

    ids: list[str] = []
    for paper in papers:
        state = state_items.get(paper.arxiv_id)
        summary_exists = (cfg.storage.data_dir / "summaries" / f"{_safe_id(paper.arxiv_id)}.md").exists()
        index_exists = (cfg.storage.data_dir / "search_index" / f"{_safe_id(paper.arxiv_id)}.json").exists()
        matches = (
            (normalized == "recommended" and state is not None and state.recommended)
            or (normalized == "selected" and state is not None and state.selected)
            or (normalized == "summarized" and ((state is not None and state.summarized) or summary_exists))
            or (normalized == "indexed" and index_exists)
            or (normalized == "feedback" and state is not None and state.feedback_added)
            or (normalized == "skipped" and state is not None and state.skipped)
        )
        if matches:
            ids.append(paper.arxiv_id)
    return ids


def prompt_review_selection(items: list[dict[str, object]]) -> list[str]:
    while True:
        selection = typer.prompt("请输入要阅读的编号, arXiv ID 或推荐等级, 用逗号分隔", default="")
        try:
            return parse_review_selection(selection, items)
        except ValueError as exc:
            typer.echo(f"选择无效: {exc}. 请重新输入, 或直接回车结束 review.", err=True)


def _load_emails(
    cfg: AppConfig,
    source: str,
    file: Path | None,
    limit: int,
    target_date: str | None = None,
) -> list[LoadedEmail]:
    if source == "manual":
        if file is None:
            raise ValueError("manual 来源需要 --file.")
        body = ManualEmailSource(file).load()
        return [LoadedEmail(message_id=file.stem, subject=file.name, body=body)]
    if source == "imap":
        return ImapEmailSource(
            host=cfg.email.imap_host,
            port=cfg.email.imap_port,
            username=cfg.email.username,
            password=cfg.email.password,
            mailbox=cfg.email.mailbox,
            sender_hint=cfg.email.arxiv_sender_hint,
        ).load_latest(limit=limit, target_date=target_date)
    raise ValueError("--source 只支持 manual 或 imap.")


def _recommend_for_date(cfg: AppConfig, date: str) -> Path:
    if not cfg.llm.api_key:
        raise ValueError("缺少 PAPER_PILOT_API_KEY, 请设置环境变量 PAPER_PILOT_API_KEY 后重试.")
    store = PaperStore(cfg.storage.data_dir)
    if not store.load_by_date(date):
        raise ValueError(f"{date} 没有论文. 请先运行 ingest.")
    return PaperRecommender(
        store,
        PreferenceMemory(cfg.storage.memory_dir),
        _llm(cfg, "recommend"),
        cfg.storage.data_dir / "recommendations",
    ).recommend(date)


def _load_recommendation_payload(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return validate_recommendation_payload(payload, expected_date=path.stem)


def _pdf_download_failure_message(arxiv_id: str, pdf_url: str, exc: Exception) -> str:
    return (
        f"PDF 下载失败. arXiv ID: {arxiv_id}. PDF URL: {pdf_url}. "
        f"错误: {exc}. 可重试命令: paper-pilot summarize {arxiv_id} --force"
    )


def _print_recommendation_items(items: list[dict[str, object]]) -> None:
    for index, item in enumerate(items, start=1):
        reason = str(item.get("reason", "")).replace("\n", " ").strip()
        if len(reason) > 120:
            reason = reason[:117] + "..."
        typer.echo(
            f"{index}. {item.get('arxiv_id', '')} | {item.get('title', '')} "
            f"| {item.get('recommendation_level', '')} | {reason}"
        )


def _print_summarize_result(result: SummarizeBatchResult) -> None:
    if result.succeeded:
        typer.echo(f"总结成功: {', '.join(result.succeeded)}")
        _print_summary_paths(result.succeeded, result.summary_paths)
    if result.skipped:
        typer.echo(f"已存在, 跳过: {', '.join(result.skipped)}")
        _print_summary_paths(result.skipped, result.summary_paths)
    if result.failed:
        typer.echo("总结失败:", err=True)
        for arxiv_id, message in result.failed.items():
            typer.echo(f"- {arxiv_id}: {message}", err=True)


def _print_summary_paths(arxiv_ids: list[str], summary_paths: dict[str, Path]) -> None:
    for arxiv_id in arxiv_ids:
        summary_path = summary_paths.get(arxiv_id)
        if summary_path is not None:
            typer.echo(f"summary 文件: {arxiv_id} | {summary_path}")


def _text_paths_for_papers(cfg: AppConfig, papers: list[Paper]) -> list[Path]:
    text_paths: list[Path] = []
    for paper in papers:
        text_path = cfg.storage.data_dir / "texts" / f"{_safe_id(paper.arxiv_id)}.txt"
        if text_path.exists():
            text_paths.append(text_path)
    return text_paths


def _compare_question(arxiv_ids: list[str]) -> str:
    joined_ids = ", ".join(arxiv_ids)
    return (
        f"请对比这些论文: {joined_ids}\n\n"
        "请输出结构化 Markdown, 至少包含以下二级标题:\n"
        "## 方法\n"
        "## 证据\n"
        "## 数据集\n"
        "## 局限\n"
        "## 可复现性\n"
        "## 适合后续阅读的理由\n"
        "只使用本地论文片段中的信息, 不要编造未给出的证据."
    )


def _recommendation_markdown_path(cfg: AppConfig, date: str) -> Path:
    return cfg.storage.data_dir / "recommendations" / f"{date}.md"


def _recommendation_json_path(cfg: AppConfig, date: str) -> Path:
    return cfg.storage.data_dir / "recommendations" / f"{date}.json"


def _recommendation_artifacts_exist(cfg: AppConfig, date: str) -> bool:
    return _recommendation_markdown_path(cfg, date).exists() and _recommendation_json_path(cfg, date).exists()


def _recommendation_items_for_date(cfg: AppConfig, date: str) -> list[dict[str, object]]:
    recommendation_json = _recommendation_json_path(cfg, date)
    if not recommendation_json.exists():
        return []
    payload = _load_recommendation_payload(recommendation_json)
    return [dict(item) for item in payload["items"]]


def _title_by_id(
    papers: list[Paper],
    recommendation_items: list[dict[str, object]],
    state_items: list[ReadingStateItem],
) -> dict[str, str]:
    titles = {paper.arxiv_id: paper.title for paper in papers}
    for item in recommendation_items:
        titles[str(item["arxiv_id"])] = str(item.get("title", titles.get(str(item["arxiv_id"]), "")))
    for item in state_items:
        if item.title:
            titles[item.arxiv_id] = item.title
    return titles


def _summarized_ids(cfg: AppConfig, papers: list[Paper], state_items: list[ReadingStateItem]) -> list[str]:
    ids = {item.arxiv_id for item in state_items if item.summarized}
    for paper in papers:
        summary_path = cfg.storage.data_dir / "summaries" / f"{_safe_id(paper.arxiv_id)}.md"
        if summary_path.exists():
            ids.add(paper.arxiv_id)
    return _ordered_ids(ids, papers)


def _indexed_ids(cfg: AppConfig, papers: list[Paper]) -> list[str]:
    ids = {
        paper.arxiv_id
        for paper in papers
        if (cfg.storage.data_dir / "search_index" / f"{_safe_id(paper.arxiv_id)}.json").exists()
    }
    return _ordered_ids(ids, papers)


def _ordered_ids(ids: set[str], papers: list[Paper]) -> list[str]:
    paper_order = {paper.arxiv_id: index for index, paper in enumerate(papers)}
    return sorted(ids, key=lambda arxiv_id: (paper_order.get(arxiv_id, len(paper_order)), arxiv_id))


def _source_recommendation_items(
    recommendation_items: list[dict[str, object]],
    state_items: list[ReadingStateItem],
) -> list[dict[str, object]]:
    if recommendation_items:
        return recommendation_items
    return [
        {
            "arxiv_id": item.arxiv_id,
            "title": item.title,
            "recommendation_level": "unknown",
        }
        for item in state_items
        if item.recommended
    ]


def _recommendation_level_counts(items: list[dict[str, object]]) -> dict[str, int]:
    counts = {"high": 0, "medium": 0, "low": 0, "unknown": 0}
    for item in items:
        level = str(item.get("recommendation_level", "unknown")).strip().lower()
        if level not in {"high", "medium", "low"}:
            level = "unknown"
        counts[level] += 1
    return counts


def _recommended_without_text_ids(
    cfg: AppConfig,
    recommendation_items: list[dict[str, object]],
    papers: list[Paper],
) -> list[str]:
    paper_order = {paper.arxiv_id: index for index, paper in enumerate(papers)}
    ids: set[str] = set()
    for item in recommendation_items:
        arxiv_id = str(item["arxiv_id"])
        if not (cfg.storage.data_dir / "texts" / f"{_safe_id(arxiv_id)}.txt").exists():
            ids.add(arxiv_id)
    return sorted(ids, key=lambda arxiv_id: (paper_order.get(arxiv_id, len(paper_order)), arxiv_id))


def _text_without_index_ids(cfg: AppConfig, papers: list[Paper]) -> list[str]:
    ids = {
        paper.arxiv_id
        for paper in papers
        if (cfg.storage.data_dir / "texts" / f"{_safe_id(paper.arxiv_id)}.txt").exists()
        and not (cfg.storage.data_dir / "search_index" / f"{_safe_id(paper.arxiv_id)}.json").exists()
    }
    return _ordered_ids(ids, papers)


def _summarized_without_feedback_ids(
    summarized_ids: list[str],
    state_items: list[ReadingStateItem],
) -> list[str]:
    feedback_ids = {item.arxiv_id for item in state_items if item.feedback_added}
    return [arxiv_id for arxiv_id in summarized_ids if arxiv_id not in feedback_ids]


def _pending_recommendation_items(
    recommendation_items: list[dict[str, object]],
    state_items: list[ReadingStateItem],
    summarized_ids: list[str],
    skipped_ids: set[str],
) -> list[dict[str, str]]:
    source_items = recommendation_items or [
        {"arxiv_id": item.arxiv_id, "title": item.title}
        for item in state_items
        if item.recommended
    ]
    summarized = set(summarized_ids)
    pending: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in source_items:
        arxiv_id = str(item["arxiv_id"])
        if arxiv_id in seen or arxiv_id in summarized or arxiv_id in skipped_ids:
            continue
        pending.append({"arxiv_id": arxiv_id, "title": str(item.get("title", ""))})
        seen.add(arxiv_id)
    return pending


def _paper_status_lines(
    papers: list[Paper],
    recommendation_items: list[dict[str, object]],
    state_items: list[ReadingStateItem],
    summarized_ids: list[str],
    indexed_ids: list[str],
    title_by_id: dict[str, str],
) -> list[str]:
    paper_order = {paper.arxiv_id: index for index, paper in enumerate(papers)}
    state_by_id = {item.arxiv_id: item for item in state_items}
    recommended_ids = {str(item["arxiv_id"]) for item in recommendation_items}
    summarized = set(summarized_ids)
    indexed = set(indexed_ids)
    all_ids = set(paper_order) | recommended_ids | set(state_by_id) | summarized | indexed
    if not all_ids:
        return ["- 无"]

    lines: list[str] = []
    for arxiv_id in sorted(all_ids, key=lambda item: (paper_order.get(item, len(paper_order)), item)):
        state = state_by_id.get(arxiv_id)
        labels: list[str] = []
        if arxiv_id in recommended_ids or (state is not None and state.recommended):
            labels.append("recommended")
        if state is not None and state.selected:
            labels.append("selected")
        if arxiv_id in summarized or (state is not None and state.summarized):
            labels.append("summarized")
        if arxiv_id in indexed:
            labels.append("indexed")
        if state is not None and state.feedback_added:
            labels.append("feedback")
        if state is not None and state.skipped:
            labels.append("skipped")
        label_text = ", ".join(labels) if labels else "none"
        lines.append(f"- {arxiv_id} | {title_by_id.get(arxiv_id, '')} | labels: {label_text}".rstrip())
    return lines


def _format_id_lines(arxiv_ids: list[str], title_by_id: dict[str, str]) -> list[str]:
    if not arxiv_ids:
        return ["- 无"]
    return [f"- {arxiv_id} | {title_by_id.get(arxiv_id, '')}".rstrip() for arxiv_id in arxiv_ids]


def _format_id_command_lines(
    arxiv_ids: list[str],
    title_by_id: dict[str, str],
    command_for_id: Callable[[str], str],
) -> list[str]:
    if not arxiv_ids:
        return ["- 无"]
    return [
        f"- {arxiv_id} | {title_by_id.get(arxiv_id, '')} | `{command_for_id(arxiv_id)}`".rstrip()
        for arxiv_id in arxiv_ids
    ]


def _format_pending_lines(items: list[dict[str, str]]) -> list[str]:
    if not items:
        return ["- 无"]
    return [f"- {item['arxiv_id']} | {item['title']}".rstrip() for item in items]


def _daily_report_commands(
    date: str,
    recommended_without_text_ids: list[str],
    text_without_index_ids: list[str],
    summarized_ids: list[str],
) -> list[str]:
    commands = [f"paper-pilot review --date {date} --select high --yes"]
    if recommended_without_text_ids:
        commands.append(f"paper-pilot summarize {' '.join(recommended_without_text_ids)}")
    if text_without_index_ids:
        commands.append(f"paper-pilot index {' '.join(text_without_index_ids)}")
    for arxiv_id in summarized_ids:
        commands.append(f'paper-pilot ask {arxiv_id} "这篇论文的核心证据是什么?"')
    commands.append(f'paper-pilot ask-date --date {date} --select summarized "这些论文共同使用了哪些证据?"')
    if summarized_ids:
        commands.append(f"paper-pilot compare --date {date} --select summarized")
    return commands


def _format_command_block(commands: list[str]) -> list[str]:
    return ["```powershell", *commands, "```"]


def _existing_path_or_pending(path: Path) -> str:
    return str(path) if path.exists() else "未生成"


def _has_index_failures(result: IndexBuildResult) -> bool:
    return any(not reason.startswith("索引已存在") for reason in result.skipped.values())


def _search_retriever(cfg: AppConfig) -> IndexedFileSearchRetriever:
    index = LocalSearchIndex(cfg.storage.data_dir / "search_index")
    return IndexedFileSearchRetriever(index, fallback=FileSearchRetriever())


def _record_feedback(cfg: AppConfig, arxiv_id: str, note: str) -> None:
    feedback_store = FeedbackStore(cfg.storage.memory_dir)
    preference = PreferenceMemory(cfg.storage.memory_dir)
    feedback_store.append(arxiv_id, note)
    if cfg.llm.api_key:
        updated = _llm(cfg, "feedback").chat(
            _prompt("update_preference.md"),
            f"# 旧偏好\n\n{preference.read()}\n\n# 新反馈\n\n- arXiv ID: {arxiv_id}\n- 反馈: {note}\n",
        )
        preference.write(updated)
        typer.echo("反馈已记录, 偏好文档已更新.")
    else:
        typer.echo("反馈已记录. 未设置 PAPER_PILOT_API_KEY, 偏好文档未更新.")


def feedback_status_lines(cfg: AppConfig, limit: int = 5) -> list[str]:
    actual_limit = max(1, limit)
    preference = PreferenceMemory(cfg.storage.memory_dir)
    feedback_store = FeedbackStore(cfg.storage.memory_dir)
    entries = feedback_store.load(limit=actual_limit)
    lines = ["# Feedback Status", "", "## Preference Summary"]
    lines.extend(_preference_summary_lines(preference.read()))
    lines.extend(["", "## Recent Feedback"])
    if not entries:
        lines.append('- 暂无反馈记录. 可运行: paper-pilot feedback ARXIV_ID --note "你的反馈"')
        return lines
    for entry in reversed(entries):
        lines.append(f"- {entry.timestamp} | {entry.arxiv_id} | {entry.note}")
    return lines


def feedback_dry_run_lines(cfg: AppConfig, arxiv_id: str, note: str) -> list[str]:
    preference = PreferenceMemory(cfg.storage.memory_dir)
    current_preference = preference.read()
    lines = [
        "# Feedback Dry run",
        "",
        "不会写入 feedback_log, 不会修改 preference, 不会调用 LLM.",
        "",
        "## 将写入的 feedback 记录",
        f"- arXiv ID: {arxiv_id}",
        f"- 反馈: {note}",
        "",
        "## 偏好更新输入摘要",
    ]
    lines.extend(_preference_summary_lines(current_preference, limit=6))
    lines.extend(
        [
            f"- 新反馈 arXiv ID: {arxiv_id}",
            f"- 新反馈内容: {note}",
        ]
    )
    if cfg.llm.api_key:
        lines.append("Dry run 模式不会调用 LLM, 正式执行时将使用 feedback 阶段模型更新偏好文档.")
    else:
        lines.append("未设置 PAPER_PILOT_API_KEY, dry-run 不会调用 LLM, 正式执行也只会记录 feedback.")
    return lines


def _preference_summary_lines(content: str, limit: int = 8) -> list[str]:
    non_empty = [line.strip() for line in content.splitlines() if line.strip()]
    if not non_empty:
        return ["- 偏好文档为空."]
    clipped = non_empty[:limit]
    if len(non_empty) > limit:
        clipped.append("...")
    return [f"- {line}" for line in clipped]


def _llm(cfg: AppConfig, task: str = "default") -> LLMClient:
    llm_config = cfg.llm_for_task(task)
    return LLMClient(
        base_url=llm_config.base_url,
        api_key=llm_config.api_key,
        model=llm_config.model,
        extra_body=llm_config.extra_body,
    )


def _prompt(name: str) -> str:
    return (Path(__file__).resolve().parent / "prompts" / name).read_text(encoding="utf-8")


def _today() -> str:
    return datetime.now().date().isoformat()


def _safe_id(arxiv_id: str) -> str:
    return arxiv_id.replace("/", "_")


def _default_config(data_dir: Path, memory_dir: Path) -> dict:
    return {
        "llm": {
            "base_url": "https://api.openai.com/v1",
            "model": "default-chat-model",
            "reasoning_effort": "medium",
            "thinking": False,
        },
        "llm_tasks": {
            "recommend": {
                "reasoning_effort": "low",
                "thinking": False,
            },
            "summarize": {
                "reasoning_effort": "high",
                "thinking": True,
            },
            "ask": {
                "reasoning_effort": "high",
                "thinking": True,
            },
            "feedback": {
                "reasoning_effort": "low",
                "thinking": False,
            },
        },
        "email": {
            "imap_host": "imap.qq.com",
            "imap_port": 993,
            "username": "",
            "mailbox": "论文推荐",
            "arxiv_sender_hint": "arxiv",
        },
        "storage": {
            "data_dir": str(data_dir),
            "memory_dir": str(memory_dir),
        },
        "features": {
            "web_search": False,
        },
        "automation": {
            "date_strategy": "required",
            "default_date": None,
            "daily_steps": "recommend,status,index,report",
        },
    }


if __name__ == "__main__":
    app()
