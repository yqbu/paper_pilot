# Integration Snapshot V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 Paper Pilot 中实现稳定、版本化、Schema 校验、原子替换的 Integration V1 Daily/Weekly Snapshot 和 manifest，并挂接现有 CLI 生命周期。

**Architecture:** 新增只依赖现有持久化 Store 的 `paper_pilot.integration` 包，公开 DTO 与内部模型显式分离。严格 Exporter 负责构建、校验和按 Snapshot → Manifest 顺序写入，CLI 通过 best-effort lifecycle 包装器触发刷新，显式修复命令则保留失败状态。

**Tech Stack:** Python 3.10+、dataclasses、Typer、pytest、jsonschema、标准库 hashlib/json/os/tempfile/uuid/importlib.resources

---

## 文件结构

**新增生产文件：**

- `src/paper_pilot/integration/__init__.py`：导出稳定公共 API。
- `src/paper_pilot/integration/errors.py`：Integration 专用异常。
- `src/paper_pilot/integration/identity.py`：arXiv ID、日期和 ISO Week 标准化。
- `src/paper_pilot/integration/hashing.py`：规范化 JSON 和 SHA-256。
- `src/paper_pilot/integration/models.py`：公开 DTO。
- `src/paper_pilot/integration/schema.py`：Schema 加载和校验。
- `src/paper_pilot/integration/atomic.py`：原子 JSON Writer。
- `src/paper_pilot/integration/builders.py`：Daily/Weekly Builder。
- `src/paper_pilot/integration/manifest.py`：Manifest Store。
- `src/paper_pilot/integration/exporter.py`：严格导出编排。
- `src/paper_pilot/integration/lifecycle.py`：CLI best-effort 刷新。
- `src/paper_pilot/integration/schemas/v1/*.schema.json`：三个 V1 JSON Schema。

**新增测试文件：**

- `tests/integration/conftest.py`
- `tests/integration/test_identity_and_hashing.py`
- `tests/integration/test_atomic_and_schema.py`
- `tests/integration/test_daily_snapshot.py`
- `tests/integration/test_weekly_snapshot.py`
- `tests/integration/test_exporter_and_manifest.py`
- `tests/integration/test_cli_integration.py`

**修改文件：**

- `pyproject.toml`：新增 jsonschema 依赖和 Schema package data。
- `src/paper_pilot/cli.py`：新增显式导出命令和生命周期调用。
- `README.md`：增加公开文档入口。
- `docs/INTEGRATION_SNAPSHOT.md`：新增用户和集成方文档。

### Task 1: 建立 Schema 契约和测试 Fixture

**Files:**

- Create: `tests/integration/conftest.py`
- Create: `tests/integration/test_atomic_and_schema.py`
- Create: `src/paper_pilot/integration/errors.py`
- Create: `src/paper_pilot/integration/schema.py`
- Create: `src/paper_pilot/integration/schemas/v1/manifest.schema.json`
- Create: `src/paper_pilot/integration/schemas/v1/daily.schema.json`
- Create: `src/paper_pilot/integration/schemas/v1/weekly.schema.json`
- Modify: `pyproject.toml`

- [ ] **Step 1: 写 Schema 加载失败测试**

```python
import pytest
from jsonschema.exceptions import ValidationError

from paper_pilot.integration.schema import validate_payload


def test_daily_schema_rejects_missing_recommendations() -> None:
    with pytest.raises(ValidationError):
        validate_payload("daily", {"meta": {}, "date": "2026-07-02", "stats": {}})
```

- [ ] **Step 2: 运行测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_atomic_and_schema.py -v`

Expected: FAIL，原因是 `paper_pilot.integration` 尚不存在。

- [ ] **Step 3: 添加 jsonschema、package data、异常和 Schema Loader**

`pyproject.toml` 增加：

```toml
dependencies = [
  "httpx>=0.27",
  "jsonschema>=4.23",
  "pypdf>=4.2",
  "python-dotenv>=1.0",
  "PyYAML>=6.0",
  "typer>=0.12",
]

[tool.setuptools.package-data]
"paper_pilot.integration" = ["schemas/v1/*.json"]
```

`schema.py` 公共 API：

```python
from __future__ import annotations

import json
from importlib.resources import files
from typing import Any, Literal

from jsonschema import Draft202012Validator

SchemaName = Literal["manifest", "daily", "weekly"]


def load_schema(name: SchemaName) -> dict[str, Any]:
    resource = files("paper_pilot.integration").joinpath("schemas", "v1", f"{name}.schema.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def validate_payload(name: SchemaName, payload: dict[str, Any]) -> None:
    Draft202012Validator(load_schema(name)).validate(payload)
```

三个 Schema 使用 Draft 2020-12、`schemaVersion: const 1`、必需字段和 `additionalProperties: false`，共享 Recommendation 字段定义保持一致。

- [ ] **Step 4: 运行 Schema 测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_atomic_and_schema.py -v`

Expected: PASS。

### Task 2: 实现身份、日期、ISO Week 和规范化哈希

**Files:**

- Create: `tests/integration/test_identity_and_hashing.py`
- Create: `src/paper_pilot/integration/identity.py`
- Create: `src/paper_pilot/integration/hashing.py`

- [ ] **Step 1: 写标准化与哈希失败测试**

```python
from paper_pilot.integration.hashing import content_hash
from paper_pilot.integration.identity import normalize_arxiv_id, parse_date, parse_iso_week


def test_normalize_arxiv_id_removes_url_prefix_pdf_and_version() -> None:
    assert normalize_arxiv_id("https://arxiv.org/pdf/2607.00001v2.pdf") == "2607.00001"


def test_generated_at_does_not_change_snapshot_hash() -> None:
    first = {"meta": {"generatedAt": "2026-01-01T00:00:00Z"}, "date": "2026-07-02"}
    second = {"meta": {"generatedAt": "2026-01-02T00:00:00Z"}, "date": "2026-07-02"}
    assert content_hash(first, snapshot=True) == content_hash(second, snapshot=True)


def test_iso_week_uses_monday_and_sunday() -> None:
    period = parse_iso_week("2026-W01")
    assert period.start.isoformat() == "2025-12-29"
    assert period.end.isoformat() == "2026-01-04"
```

- [ ] **Step 2: 运行测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_identity_and_hashing.py -v`

Expected: FAIL，缺少目标模块。

- [ ] **Step 3: 实现确定性工具函数**

```python
@dataclass(frozen=True)
class IsoWeek:
    period: str
    start: date
    end: date


def parse_date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"无效日期: {value}")
    return parsed


def parse_iso_week(value: str) -> IsoWeek:
    match = re.fullmatch(r"(\d{4})-W(\d{2})", value)
    if match is None:
        raise ValueError(f"无效 ISO Week: {value}")
    start = date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    if f"{start.isocalendar().year}-W{start.isocalendar().week:02d}" != value:
        raise ValueError(f"无效 ISO Week: {value}")
    return IsoWeek(value, start, start + timedelta(days=6))


def content_hash(payload: Mapping[str, Any], *, snapshot: bool) -> str:
    normalized = strip_volatile_fields(payload, snapshot=snapshot)
    encoded = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"
```

- [ ] **Step 4: 运行测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_identity_and_hashing.py -v`

Expected: PASS。

### Task 3: 实现原子 JSON Writer

**Files:**

- Modify: `tests/integration/test_atomic_and_schema.py`
- Create: `src/paper_pilot/integration/atomic.py`

- [ ] **Step 1: 写 replace 失败保留旧文件测试**

```python
def test_atomic_writer_preserves_old_file_when_replace_fails(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "snapshot.json"
    target.write_text('{"old": true}', encoding="utf-8")
    writer = AtomicJsonWriter()
    monkeypatch.setattr(os, "replace", Mock(side_effect=OSError("replace failed")))

    with pytest.raises(OSError, match="replace failed"):
        writer.write(target, {"new": True}, validator=lambda payload: None)

    assert json.loads(target.read_text(encoding="utf-8")) == {"old": True}
    assert list(tmp_path.glob("*.tmp")) == []
```

- [ ] **Step 2: 运行测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_atomic_and_schema.py::test_atomic_writer_preserves_old_file_when_replace_fails -v`

Expected: FAIL，缺少 `AtomicJsonWriter`。

- [ ] **Step 3: 实现同目录临时写入、回读校验和 replace**

```python
class AtomicJsonWriter:
    def write(
        self,
        target: Path,
        payload: dict[str, Any],
        validator: Callable[[dict[str, Any]], None],
    ) -> Path:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_path = Path(handle.name)
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            checked = json.loads(temp_path.read_text(encoding="utf-8"))
            validator(checked)
            os.replace(temp_path, target)
            return target
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
```

- [ ] **Step 4: 运行原子写入测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_atomic_and_schema.py -v`

Expected: PASS。

### Task 4: 实现 DTO 与 Daily Snapshot Builder

**Files:**

- Create: `src/paper_pilot/integration/models.py`
- Create: `src/paper_pilot/integration/builders.py`
- Create: `tests/integration/test_daily_snapshot.py`
- Modify: `tests/integration/conftest.py`

- [ ] **Step 1: 写 Daily Schema、缺 Paper、排序、Stats 和 available 测试**

```python
def test_daily_builder_exports_missing_paper_and_stable_stats(integration_data: Path) -> None:
    write_recommendations(
        integration_data,
        "2026-07-02",
        [recommendation("2607.00002", rank=2), recommendation("arXiv:2607.00001v2", rank=1)],
    )
    ReadingStateStore(integration_data).upsert_recommended(
        "2026-07-02",
        [{"arxiv_id": "2607.00001", "title": "First"}, {"arxiv_id": "2607.00002", "title": "Second"}],
    )
    ReadingStateStore(integration_data).mark_summarized("2026-07-02", ["2607.00002"])

    snapshot = DailySnapshotBuilder(integration_data).build("2026-07-02", generated_at="2026-07-13T00:00:00Z")

    validate_payload("daily", snapshot)
    assert [item["arxivId"] for item in snapshot["recommendations"]] == ["2607.00001", "2607.00002"]
    assert snapshot["recommendations"][0]["authors"] == []
    assert snapshot["stats"] == {
        "recommendationCount": 2,
        "availableCount": 1,
        "summarizedCount": 1,
        "skippedCount": 0,
    }
```

- [ ] **Step 2: 运行 Daily 测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_daily_snapshot.py -v`

Expected: FAIL，缺少 Builder。

- [ ] **Step 3: 实现公开 DTO 和 Daily 映射**

DTO 使用 frozen dataclass 和显式 `to_dict()`，公共函数签名：

```python
class DailySnapshotBuilder:
    def __init__(self, data_dir: str | Path, provider_version: str | None = None) -> None:
        ...

    def build(self, date_value: str, *, generated_at: str | None = None) -> dict[str, Any]:
        ...
```

实现规则：读取 `recommendations/<date>.json`；不存在时按空 items 构建；Paper 以规范化 ID 索引；ReadingState 同样规范化；Recommendation 映射不得包含 Abstract；先构造不含 hash 的业务 payload，再计算 hash 并填充 `meta.revision` 和 `meta.contentHash`。

- [ ] **Step 4: 运行 Daily 测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_daily_snapshot.py -v`

Expected: PASS。

### Task 5: 实现 Weekly Snapshot Builder

**Files:**

- Modify: `src/paper_pilot/integration/builders.py`
- Create: `tests/integration/test_weekly_snapshot.py`

- [ ] **Step 1: 写 ISO Week、去重和空周失败测试**

```python
def test_weekly_builder_deduplicates_by_best_rank_then_newest_date(integration_data: Path) -> None:
    write_recommendations(integration_data, "2026-06-29", [recommendation("2607.00001", rank=1, title="Older")])
    write_recommendations(integration_data, "2026-07-02", [recommendation("2607.00001", rank=1, title="Newer")])

    snapshot = WeeklySnapshotBuilder(integration_data).build("2026-W27", generated_at="2026-07-13T00:00:00Z")

    assert snapshot["startDate"] == "2026-06-29"
    assert snapshot["endDate"] == "2026-07-05"
    assert len(snapshot["opportunities"]) == 1
    assert snapshot["opportunities"][0]["title"] == "Newer"


def test_weekly_builder_returns_schema_valid_empty_week(tmp_path: Path) -> None:
    snapshot = WeeklySnapshotBuilder(tmp_path).build("2026-W28")
    validate_payload("weekly", snapshot)
    assert snapshot["opportunities"] == []
```

- [ ] **Step 2: 运行 Weekly 测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_weekly_snapshot.py -v`

Expected: FAIL，缺少 Weekly Builder。

- [ ] **Step 3: 实现 persisted-only Weekly 聚合**

```python
class WeeklySnapshotBuilder:
    def __init__(self, data_dir: str | Path, provider_version: str | None = None) -> None:
        self.daily_builder = DailySnapshotBuilder(data_dir, provider_version)

    def build(self, period_value: str, *, generated_at: str | None = None) -> dict[str, Any]:
        period = parse_iso_week(period_value)
        candidates = [
            item
            for day in iter_dates(period.start, period.end)
            for item in self.daily_builder.build_business_recommendations(day.isoformat())
        ]
        opportunities = deduplicate_opportunities(candidates)
        return finalize_weekly_payload(period, opportunities, generated_at)
```

去重 key 严格采用 rank、负日期、负更新时间、规范化 JSON，最终输出再按 rank 和 arxivId 排序。

- [ ] **Step 4: 运行 Weekly 测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_weekly_snapshot.py -v`

Expected: PASS。

### Task 6: 实现 Manifest Store 和 Exporter

**Files:**

- Create: `src/paper_pilot/integration/manifest.py`
- Create: `src/paper_pilot/integration/exporter.py`
- Create: `src/paper_pilot/integration/__init__.py`
- Create: `tests/integration/test_exporter_and_manifest.py`

- [ ] **Step 1: 写 instanceId、revision、写入顺序和失败保留测试**

```python
def test_exporter_preserves_instance_id_and_updates_all_revisions(integration_data: Path) -> None:
    exporter = IntegrationExporter(integration_data)
    first = exporter.export_date("2026-07-02")
    first_manifest = load_json(first.manifest_path)
    first_daily = load_json(first.daily_path)
    first_weekly = load_json(first.weekly_path)

    ReadingStateStore(integration_data).mark_skipped("2026-07-02", ["2607.00001"])
    second = exporter.export_date("2026-07-02")

    assert load_json(second.manifest_path)["instanceId"] == first_manifest["instanceId"]
    assert load_json(second.daily_path)["meta"]["revision"] != first_daily["meta"]["revision"]
    assert load_json(second.weekly_path)["meta"]["revision"] != first_weekly["meta"]["revision"]
    assert load_json(second.manifest_path)["revision"] != first_manifest["revision"]


def test_exporter_writes_manifest_last(integration_data: Path) -> None:
    calls: list[str] = []
    writer = RecordingWriter(calls)
    IntegrationExporter(integration_data, writer=writer).export_date("2026-07-02")
    assert calls[-1] == "manifest.json"
```

- [ ] **Step 2: 运行 Exporter 测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_exporter_and_manifest.py -v`

Expected: FAIL，缺少 Exporter。

- [ ] **Step 3: 实现 Manifest inventory 和严格导出**

```python
@dataclass(frozen=True)
class ExportResult:
    manifest_path: Path
    daily_path: Path | None = None
    weekly_path: Path | None = None


class IntegrationExporter:
    def export_date(self, date_value: str) -> ExportResult:
        actual_date = parse_date(date_value)
        period = iso_week_for_date(actual_date)
        daily_path = self._write_daily(actual_date.isoformat())
        weekly_path = self._write_weekly(period.period)
        manifest_path = self.manifest_store.write_manifest()
        return ExportResult(manifest_path, daily_path, weekly_path)

    def export_week(self, period_value: str) -> ExportResult:
        period = parse_iso_week(period_value)
        weekly_path = self._write_weekly(period.period)
        manifest_path = self.manifest_store.write_manifest()
        return ExportResult(manifest_path, weekly_path=weekly_path)
```

Manifest Store 扫描 `v1/daily/*.json` 与 `v1/weekly/*.json`，逐一 JSON 解析并校验对应 Schema，使用相对路径和 contentHash 计算 inventory revision。现有 Manifest 有效时复用 `instanceId`，无 Manifest 时生成 UUID v4。

- [ ] **Step 4: 运行 Exporter 测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_exporter_and_manifest.py -v`

Expected: PASS。

### Task 7: 增加 CLI 修复命令和生命周期挂接

**Files:**

- Create: `src/paper_pilot/integration/lifecycle.py`
- Modify: `src/paper_pilot/cli.py`
- Create: `tests/integration/test_cli_integration.py`

- [ ] **Step 1: 写 CLI 不调用 LLM、参数互斥和安全失败测试**

```python
def test_export_integration_date_rebuilds_without_llm(tmp_path: Path, monkeypatch) -> None:
    config_path, data_dir = write_config_and_data(tmp_path)
    monkeypatch.setattr(cli_module, "_llm", Mock(side_effect=AssertionError("LLM 不应被调用")))

    result = runner.invoke(app, ["export-integration", "--config", str(config_path), "--date", "2026-07-02"])

    assert result.exit_code == 0
    assert (data_dir / "integration" / "v1" / "daily" / "2026-07-02.json").exists()


def test_export_integration_requires_exactly_one_selector(tmp_path: Path) -> None:
    config_path, _ = write_config_and_data(tmp_path)
    result = runner.invoke(app, ["export-integration", "--config", str(config_path)])
    assert result.exit_code == 1
    assert "必须且只能提供一个" in result.output


def test_safe_refresh_logs_and_does_not_raise(caplog, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(IntegrationExporter, "export_date", Mock(side_effect=IntegrationExportError("boom")))
    refresh_integration_safely(tmp_path, "2026-07-02", "test")
    assert "2026-07-02" in caplog.text
```

- [ ] **Step 2: 运行 CLI Integration 测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_cli_integration.py -v`

Expected: FAIL，命令和 lifecycle 不存在。

- [ ] **Step 3: 实现命令与现有编排挂接**

```python
@app.command("export-integration")
def export_integration(
    config: Path = typer.Option(Path("config.yaml"), "--config", help="配置文件路径."),
    date: str | None = typer.Option(None, "--date", help="重建指定日期及对应 ISO Week."),
    week: str | None = typer.Option(None, "--week", help="重建指定 ISO Week."),
) -> None:
    if (date is None) == (week is None):
        _fail("--date 和 --week 必须且只能提供一个.", "Integration 导出失败")
    exporter = IntegrationExporter(load_config(config).storage.data_dir)
    try:
        result = exporter.export_date(date) if date is not None else exporter.export_week(week or "")
    except IntegrationError as exc:
        _fail(str(exc), "Integration 导出失败")
    typer.echo(f"Integration Manifest: {result.manifest_path}")
```

挂接点：

- `recommend()` 在 `_recommend_for_date()` 后先调用 `sync_reading_state_from_recommendations()`，再安全刷新。
- `review()` 在无选择提前返回前刷新；正常分支在所有 mark 完成后刷新；失败总结仍在状态写入后刷新。
- `run_daily_steps()` 在循环成功结束后刷新一次。

安全包装器只捕获 `IntegrationError`，记录 `logger.error(..., exc_info=True)`，不捕获无关编程错误。

- [ ] **Step 4: 运行 CLI Integration 和现有 CLI 测试**

Run: `.venv\Scripts\python.exe -m pytest tests/integration/test_cli_integration.py tests/test_cli.py -v`

Expected: PASS。

### Task 8: 补齐文档和打包契约

**Files:**

- Create: `docs/INTEGRATION_SNAPSHOT.md`
- Modify: `README.md`
- Modify: `tests/test_project_layout.py`

- [ ] **Step 1: 写文档入口和 package resource 失败测试**

```python
def test_integration_docs_and_packaged_schemas_exist() -> None:
    root = Path(__file__).resolve().parents[1]
    assert (root / "docs" / "INTEGRATION_SNAPSHOT.md").exists()
    assert "INTEGRATION_SNAPSHOT.md" in (root / "README.md").read_text(encoding="utf-8")
    assert load_schema("manifest")["$schema"] == "https://json-schema.org/draft/2020-12/schema"
```

- [ ] **Step 2: 运行测试并确认 RED**

Run: `.venv\Scripts\python.exe -m pytest tests/test_project_layout.py -v`

Expected: FAIL，文档尚不存在。

- [ ] **Step 3: 新增 Integration 文档并更新 README**

文档必须包含：目录结构、三个 Schema 路径、available 产品语义、Atomic Write 保证、revision/contentHash、V1/v2 升级规则、内部目录非 API 声明、CLI date/week 重建命令、跨文件非事务限制。

- [ ] **Step 4: 运行文档与布局测试并确认 GREEN**

Run: `.venv\Scripts\python.exe -m pytest tests/test_project_layout.py -v`

Expected: PASS。

### Task 9: 完整验证和最终单提交

**Files:**

- Verify: all changed files

- [ ] **Step 1: 运行 Integration 定向测试**

Run: `.venv\Scripts\python.exe -m pytest tests/integration -v`

Expected: 全部 PASS，0 failures。

- [ ] **Step 2: 运行完整 Python 测试**

Run: `.venv\Scripts\python.exe -m pytest`

Expected: 全部 PASS，0 failures。

- [ ] **Step 3: 运行 Python lint 和打包检查**

Run: `.venv\Scripts\python.exe -m compileall -q src tests`

Run: `.venv\Scripts\python.exe -m pip install -e .[dev]`

Expected: 两个命令 exit 0，Schema package data 可由 `importlib.resources` 读取。

- [ ] **Step 4: 运行 Rust/Tauri 检查**

Run: `cargo check --manifest-path desktop/src-tauri/Cargo.toml`

Expected: exit 0。

- [ ] **Step 5: 运行 TypeScript 类型检查和构建**

Run: `npm.cmd run build --prefix desktop`

Expected: `vue-tsc --noEmit` 和 Vite build 均 exit 0。

- [ ] **Step 6: 核对范围和 Diff**

Run: `git status --short`

Run: `git diff --check HEAD^`

Run: `git diff --stat HEAD^`

Expected: 无 Workbench、Vue、Rust 或 TypeScript 源码修改；无空白错误。

- [ ] **Step 7: amend 为最终 Conventional Commit**

```powershell
git add -f docs/superpowers/specs/2026-07-13-workbench-integration-snapshot-design.md docs/superpowers/plans/2026-07-13-integration-snapshot-v1.md
git add pyproject.toml README.md docs/INTEGRATION_SNAPSHOT.md src/paper_pilot/integration tests/integration src/paper_pilot/cli.py tests/test_project_layout.py
git commit --amend -m "feat: add integration snapshot v1"
```

Expected: 相对 `origin/master` 只有一个 `feat: add integration snapshot v1` 提交。
