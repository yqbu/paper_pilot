# Workbench Integration Snapshot V1 设计规范

## 目标

在 `storage.data_dir` 下新增稳定、版本化、只读、文件式的 Integration Snapshot，使未来 Workbench 只依赖公开契约，不依赖 Paper Pilot 的内部文件布局。

本次只修改 Paper Pilot。Workbench、现有 Tauri `DaySnapshot`、TypeScript 类型和 UI 均不修改。

## 方案选择

采用独立 `paper_pilot.integration` 包，由 CLI 作为应用编排层调用。

该方案满足以下边界：

- Integration 可以读取 `PaperStore`、`ReadingStateStore` 和持久化 Recommendation JSON。
- `PaperStore`、`ReadingStateStore` 和 Recommendation 模块不导入 Integration。
- CLI 只负责调用公开 Exporter，不承载 DTO 构造、Schema 校验、哈希或文件写入逻辑。
- 导出不调用 LLM，不下载 PDF，不读取正文、向量或搜索索引内容。

不采用 Store 内自动导出，因为这会形成内部存储层对公开集成层的反向依赖。不引入事件总线，因为当前单进程、文件式架构不需要额外基础设施。

## 目录与模块

生产模块放在 `src/paper_pilot/integration/`：

- `models.py`：Integration V1 DTO，只表达公开字段。
- `identity.py`：arXiv ID 标准化和稳定 `instanceId` 处理。
- `hashing.py`：规范化 JSON、`contentHash` 和 revision 计算。
- `schema.py`：加载并执行 JSON Schema 校验。
- `atomic.py`：同目录临时文件写入、回读校验和原子替换。
- `builders.py`：Daily 与 Weekly Snapshot Builder。
- `manifest.py`：读取、构建和维护 manifest。
- `exporter.py`：Daily Exporter、Weekly Exporter 和统一刷新入口。
- `lifecycle.py`：供 CLI 使用的 best-effort 刷新包装器。

Schema 放在 `src/paper_pilot/integration/schemas/v1/`，并通过 setuptools package data 随 Python 包发布：

- `manifest.schema.json`
- `daily.schema.json`
- `weekly.schema.json`

JSON Schema 是公开 Integration V1 的校验权威。DTO 是内部到公开契约的显式映射层，不复用 Paper、Recommendation 或 ReadingState 的序列化结构。

## 输出目录

```text
data/integration/
├── manifest.json
└── v1/
    ├── daily/
    │   └── YYYY-MM-DD.json
    └── weekly/
        └── YYYY-Www.json
```

`data/integration/` 是公开只读接口。以下目录仍为内部实现，不是公共 API：

- `data/papers/`
- `data/recommendations/`
- `data/reading_state/`
- `data/reports/`
- `data/summaries/`
- `data/search_index/`
- `data/texts/`
- `data/pdfs/`

## 公共字段约定

公开 JSON 使用 camelCase。时间使用 UTC RFC 3339 字符串。`schemaVersion` 固定为整数 `1`，`providerId` 固定为 `paper_pilot`，`providerVersion` 读取已安装包元数据中的项目版本。

### arXiv ID

稳定身份使用规范化 `arxivId`：

1. 去除首尾空白。
2. 接受纯 ID、`arXiv:` 前缀、arXiv abstract URL 和 PDF URL。
3. URL 输入去除查询参数、锚点和 `.pdf` 后缀。
4. 去除末尾版本号，如 `v2`。
5. 新式 ID 保留 `YYMM.NNNNN` 形式，旧式 ID 保留分类斜杠形式。

内部文件名转义不影响公开 `arxivId`。

### Daily Recommendation

Daily Snapshot 的每个 Recommendation 包含：

- `arxivId`
- `title`
- `authors`
- `rank`
- `recommendationLevel`
- `reason`
- `preferenceRationale`
- `arxivUrl`
- `pdfUrl`
- `readingState`
- `sourceRef`

`preferenceRationale` 和缺失的 `readingState.updatedAt` 可为 `null`。其余字符串字段不得缺失；未知但合法的内容使用空字符串或 `unknown`，不使用内部模型对象占位。

缺少 Paper 详情时，Builder 使用 Recommendation 的 `title`，将 `authors` 设为空数组，并根据规范化 `arxivId` 构造 arXiv abstract/PDF URL，因此 Recommendation 仍为合法完整对象。

`sourceRef` 固定包含：

```json
{
  "providerId": "paper_pilot",
  "arxivId": "2607.00001",
  "date": "2026-07-02"
}
```

Daily Recommendation 按 `rank` 升序、`arxivId` 升序稳定排序。

### available 语义

`available` 表示“可供探索”，不是未读任务、积压或债务。

一个 Recommendation 在满足以下条件时计入 `availableCount`：

- 已被推荐。
- `readingState.summarized` 为 `false`。
- `readingState.skipped` 为 `false`。

`selected` 和 `feedbackAdded` 不影响 available 判定。

Daily Stats 包含：

- `recommendationCount`
- `availableCount`
- `summarizedCount`
- `skippedCount`

### Weekly Snapshot

Weekly Snapshot 使用 ISO Week，`period` 格式为 `YYYY-Www`。`startDate` 为周一，`endDate` 为周日。

Weekly Builder 只读取该 ISO Week 中已经持久化的 Recommendation、Paper 和 ReadingState 数据，不调用 LLM。没有任何数据时仍输出通过 Schema 校验的空 Snapshot。

跨日相同 `arxivId` 按以下顺序去重：

1. 保留更小的 `rank`。
2. `rank` 相同时保留 `sourceRef.date` 更新的记录。
3. 日期相同时保留 `readingState.updatedAt` 更新的记录。
4. 仍相同时使用规范化 JSON 字典序作为确定性决胜规则。

去重后的 `opportunities` 按 `rank`、`arxivId` 稳定排序。`recommendationCount` 是去重后的机会数量，`availableCount` 使用与 Daily 相同的语义。

## 哈希与 Revision

所有摘要使用 SHA-256，字符串格式为 `sha256:<hex>`。

规范化 JSON 使用 UTF-8、对象键排序、紧凑分隔符和稳定数组顺序。Snapshot 的 `contentHash` 计算排除：

- `meta.generatedAt`
- `meta.contentHash`
- `meta.revision`

Daily 和 Weekly 的 `revision` 采用各自的 `contentHash`。因此相同持久化输入会产生相同业务内容、`contentHash` 和 revision，单独改变 `generatedAt` 不会改变它们。

Manifest revision 根据当前所有 V1 Daily/Weekly Snapshot 的相对路径和 `contentHash` 排序后计算。任一公开 Snapshot 内容变化都会改变 Manifest revision，即使被修改的文件不是最新日期。

Manifest 的 `contentHash` 对公开 Manifest JSON 计算，排除 `generatedAt` 和 `contentHash`，但包含已经独立计算出的 revision。这样 Manifest hash 不存在自引用，并会随 Snapshot inventory 变化。

消费者只比较 revision 是否相等，不解析其内部含义。

## instanceId

首次创建 Manifest 时生成 UUID v4，并写入 `instanceId`。后续导出必须从现有有效 Manifest 读取并复用该值。

`instanceId` 不使用绝对路径、计算机名、用户名或 data directory 派生，因此移动项目目录不会改变实例身份。

如果现有 Manifest 无法解析或未通过 Schema 校验，自动导出记录错误并保留旧文件，不静默生成新身份。显式修复命令返回失败，要求用户先修复或备份损坏的 Manifest。

## Schema 与版本升级

Python 每次写入前都使用 `jsonschema` 校验完整 payload。项目新增 `jsonschema>=4.23` 运行时依赖。

V1 目录内只允许新增向后兼容的可选字段。删除字段、重命名字段、改变既有字段类型或语义属于破坏性变更，必须新增 `v2/` 目录和新的 Schema，不覆盖 V1。

Rust/Tauri 和 TypeScript 不消费本次 Integration Snapshot，因此不增加 Workbench 类型，也不复制新的 DTO。现有 DaySnapshot 继续读取内部数据。

## 原子写入

每个 JSON 文件采用以下流程：

1. 在目标文件所在目录创建唯一临时文件。
2. 将完整 JSON 以 UTF-8 和 2 空格缩进写入。
3. flush 并 `fsync` 临时文件。
4. 回读临时文件并执行 `json.loads`。
5. 对回读结果执行对应 JSON Schema 校验。
6. 使用 `os.replace` 原子替换目标文件。
7. 失败时删除临时文件，并保留原目标文件。

一次日期刷新按 Daily、对应 Weekly、Manifest 的顺序写入。Manifest 永远最后写入，因此不会声明尚未成功写出的最新文件。

文件系统不能提供多个独立路径之间的统一事务。如果 Daily 已成功替换而 Weekly 随后失败，Daily 仍是合法、完整的新 Snapshot，Manifest 保持旧 revision。下一次自动刷新或显式修复命令会重新收敛 Weekly 和 Manifest；不会产生截断 JSON 或指向不存在文件的 Manifest。

## 导出生命周期

公开入口分为严格导出和安全刷新：

- `IntegrationExporter.export_date(date)`：重建指定 Daily、对应 ISO Weekly，最后更新 Manifest；失败向调用者抛出异常。
- `IntegrationExporter.export_week(period)`：重建指定 Weekly，最后更新 Manifest；失败向调用者抛出异常。
- `refresh_integration_safely(data_dir, date, reason)`：CLI 生命周期调用，捕获异常并通过标准 logging 记录带日期和原因的诊断，不改变原命令成功状态。

CLI 在以下持久化变化完成后调用安全刷新：

- 推荐 JSON 保存并完成 ReadingState 推荐同步。
- review 更新 selected、summarized、skipped 或 feedbackAdded 后。
- Daily Pipeline 完成后。

同一 CLI 流程内的多个状态变化允许合并为一次最终刷新，避免重复构建。同一次刷新只重建受影响日期和对应 ISO Week。

直接调用 `ReadingStateStore` 的第三方 Python 代码不会隐式导出；调用者需要显式调用 Exporter。这保持 Store 的单一职责和依赖方向。Paper Pilot 当前产品状态变更均由 CLI 编排并挂接。

## CLI 修复入口

新增 Typer 命令：

```text
paper-pilot export-integration --date YYYY-MM-DD
paper-pilot export-integration --week YYYY-Www
```

规则：

- `--date` 和 `--week` 必须且只能提供一个。
- 日期和 ISO Week 使用严格格式校验。
- 命令只读取本地持久化数据，不实例化 LLM Client，不联网，不下载文件。
- 成功时输出生成的 Snapshot 和 Manifest 路径。
- 失败时沿用现有 CLI 短错误格式并返回非零状态。

## 错误处理

- Schema、JSON、日期、周期和 Manifest 错误使用专用 Integration 异常向上报告。
- 显式修复命令报告错误并失败，便于自动化发现问题。
- 现有推荐、review 和 daily 流程使用安全刷新，导出失败只记录诊断，不回滚已经成功的内部业务写入。
- 原子 Writer 失败不得破坏目标路径的上一个有效 JSON。
- 日志不得包含 API key、邮箱授权码、Prompt、Abstract、PDF 正文或其他敏感内容。

## 测试设计

所有生产行为先写失败测试，再做最小实现。Fixture 使用 pytest `tmp_path`，不访问开发者真实 `data_dir`。

测试分组如下：

1. `test_integration_identity.py`
   - 首次导出生成 UUID `instanceId`。
   - 再次导出和移动 data directory 后复用 `instanceId`。
2. `test_integration_daily.py`
   - Daily 输出通过 V1 Schema。
   - 缩减内部 Paper fixture 不影响公开字段稳定性。
   - 缺失 Paper 详情仍输出 Recommendation。
   - arXiv ID、排序、Stats 和 available 语义正确。
3. `test_integration_weekly.py`
   - ISO Week 边界、跨年周、去重和稳定排序正确。
   - 空周输出合法空 Snapshot。
4. `test_integration_hashing.py`
   - 相同输入产生相同业务内容和 hash。
   - `generatedAt` 单独变化不改变 hash。
   - ReadingState 变化改变 Daily、Weekly 和 Manifest revision。
5. `test_integration_atomic.py`
   - JSON 与 Schema 校验发生在 replace 前。
   - replace 或校验失败时保留旧目标文件。
   - Manifest 在 Daily 和 Weekly 之后写入。
6. `test_integration_cli.py`
   - `--date` 与 `--week` 重建正确。
   - 参数互斥和格式错误可诊断。
   - 命令不创建或调用 LLM。
   - 自动刷新失败不改变现有命令结果。
7. 现有测试
   - 完整 Python 测试保持通过。
   - Rust/Tauri check、TypeScript build/typecheck 和项目既有构建流程保持通过。

JSON Schema 本身使用有效和无效 fixture 做契约测试，确保必需字段、类型和 `schemaVersion` 不漂移。

## 文档

实现时新增 `docs/INTEGRATION_SNAPSHOT.md`，说明目录、三个 V1 Schema、available 语义、原子写入保证、hash/revision、升级规则、内部目录边界和 CLI 重建方式，并在 README 的 Project Docs 中添加入口。

## 非目标

本次不实现：

- Workbench Adapter。
- HTTP Server。
- 云同步或 Deep Link。
- 向量同步。
- 新的论文管理功能。
- UI、交互或产品改版。
- Rust/TypeScript Integration DTO。

## 验收与提交

完成后运行 Integration 定向测试、完整 pytest、JSON Schema 契约测试、Python lint、Tauri/Rust check、TypeScript typecheck/build 和项目已有构建命令。

最终只创建一个边界清晰的 Conventional Commit，包含 Integration 模块、Schema、CLI 挂接、测试和文档，不包含 Workbench 或 UI 修改。
