# Integration Snapshot

Paper Pilot 可以在配置的 `storage.data_dir` 下生成稳定、版本化、只读的公开 Integration Snapshot。未来 Workbench 等消费者应读取这些文件，不应读取 Paper Pilot 的内部存储目录。

## 目录结构

```text
data/integration/
├── manifest.json
└── v1/
    ├── daily/
    │   └── YYYY-MM-DD.json
    └── weekly/
        └── YYYY-Www.json
```

`manifest.json` 描述 Provider、实例身份、当前 revision、最新 Daily/Weekly 周期、能力列表和文件模式。`v1/` 是首版公开契约目录；破坏兼容性的变更必须写入新的版本目录。

## V1 JSON Schema

V1 契约由随 Python 包发布的三个 JSON Schema 定义：

- `paper_pilot/integration/schemas/v1/manifest.schema.json`
- `paper_pilot/integration/schemas/v1/daily.schema.json`
- `paper_pilot/integration/schemas/v1/weekly.schema.json`

所有 Python 输出在替换目标文件前都会完成 JSON 回读和 Schema 校验。公开字段使用 camelCase，`schemaVersion` 固定为 `1`，`providerId` 固定为 `paper_pilot`。

## Daily Snapshot

Daily Snapshot 包含指定日期的全部 Recommendation、每条 Recommendation 的紧凑论文信息和 ReadingState，以及以下 Stats：

- `recommendationCount`
- `availableCount`
- `summarizedCount`
- `skippedCount`

公开对象不会输出 Abstract、PDF 正文、向量、搜索索引、LLM Prompt、邮件 ID 或内部写入时间。缺少 Paper 详情时，导出器仍会使用 Recommendation 标题、空作者数组和规范化 arXiv URL 生成合法对象。

Recommendation 按 `rank`、`arxivId` 稳定排序。公开 `arxivId` 会去除 `arXiv:` 前缀、URL 包装、`.pdf` 后缀和末尾版本号。

## available 语义

`available` 表示“可供探索”，不是未读任务、积压或债务。

一个 Recommendation 在已推荐、未 summarized 且未 skipped 时计入 `availableCount`。`selected` 和 `feedbackAdded` 不影响 available 判定。Snapshot 可以包含当天全部 Recommendation，内容预算由消费者自行执行。

## Weekly Snapshot

Weekly Snapshot 使用 ISO Week，周期格式为 `YYYY-Www`，范围始终为周一到周日。

周度导出只读取已经持久化的 Paper Pilot 数据，不调用 LLM。跨日相同 `arxivId` 会去重：优先保留更小的 rank；rank 相同时保留日期更新的记录；日期相同时参考 ReadingState 更新时间。最终结果继续按 rank 和 arxivId 稳定排序。

没有持久化数据的周会生成合法空 Snapshot，不报错。

## Atomic Write 保证

每个公开 JSON 文件使用同目录临时文件写入：

1. 写入完整 UTF-8 JSON。
2. flush 并 `fsync` 临时文件。
3. 回读并执行 `json.loads`。
4. 使用对应 V1 Schema 校验。
5. 通过 `os.replace` 原子替换目标文件。

失败时会删除临时文件，并保留目标路径上的上一个有效文件。一次日期刷新依次写 Daily、对应 Weekly，最后写 Manifest，因此 Manifest 不会声明尚未成功写出的最新文件。

多个独立路径无法形成统一文件系统事务。如果 Daily 已替换而 Weekly 随后失败，Daily 仍是完整、合法的新文件，Manifest 保持旧 revision；下一次自动刷新或显式重建会使 Weekly 和 Manifest 收敛。

## contentHash 与 revision

所有摘要使用 `sha256:<hex>` 格式。规范化 JSON 使用 UTF-8、对象键排序、紧凑分隔符和稳定数组顺序。

Daily/Weekly `contentHash` 排除 `generatedAt`、`contentHash` 和 revision，因此相同业务输入会产生相同 hash，单独改变生成时间不会制造内容变化。Daily/Weekly revision 与各自 contentHash 相同。

Manifest revision 根据所有 V1 Snapshot 的相对路径和 contentHash 计算，任一历史 Snapshot 内容变化都会更新 Manifest revision。消费者应只比较 revision 相等性，不解析其内部结构。

`instanceId` 首次导出时生成 UUID v4，后续从有效 Manifest 读取。它不依赖绝对路径，因此移动包含 Manifest 的 data directory 不会改变实例身份。

## 自动刷新生命周期

Paper Pilot 在以下持久化流程完成后 best-effort 刷新受影响日期和对应 ISO Week：

- 推荐 JSON 保存并同步 ReadingState。
- review 更新 selected、summarized、skipped 或 feedbackAdded。
- Daily Pipeline 完成。

自动导出错误会记录诊断信息，不会让原推荐或阅读流程失败。直接从 Python 调用 `PaperStore` 或 `ReadingStateStore` 不会隐式触发导出；调用方需要显式使用 `IntegrationExporter`。

## CLI 重建

重建指定日期及对应 ISO Week：

```powershell
paper-pilot export-integration --date 2026-07-02
```

重建指定 ISO Week：

```powershell
paper-pilot export-integration --week 2026-W27
```

两个参数必须且只能提供一个。命令只读取本地持久化数据，不调用 LLM，不联网，不下载 PDF。

## Schema 升级规则

V1 内只允许新增向后兼容的可选字段。删除或重命名字段、改变既有字段类型或语义都属于破坏性变化，必须新增 `v2/` 目录和独立 Schema。V1 文件不得被破坏性升级覆盖。

## 非公共内部目录

以下目录是 Paper Pilot 的内部实现，不是公共 Integration API：

- `data/papers/`
- `data/recommendations/`
- `data/reading_state/`
- `data/reports/`
- `data/summaries/`
- `data/search_index/`
- `data/texts/`
- `data/pdfs/`

内部目录结构可以在不改变 Integration V1 的前提下演进。

## 当前边界

Integration Snapshot 是文件式只读输出。本功能不包含 Workbench Adapter、HTTP Server、云同步、Deep Link、向量同步、Rust/TypeScript Integration DTO 或 UI 改版。现有 Tauri `DaySnapshot` 继续读取 Paper Pilot 内部数据，不消费本契约。
