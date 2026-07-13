# Local Data Formats

本文档冻结 Paper Pilot v1.0 的本地文件格式. v1.x 允许新增可选字段, 但不得破坏旧 JSON, 旧 Markdown 日志和现有 CLI 读取逻辑.

## 通用约定

- 所有文本文件使用 UTF-8.
- 本地数据默认位于 `config.yaml` 的 `storage.data_dir`, 初始值为 `data`.
- 本地记忆默认位于 `config.yaml` 的 `storage.memory_dir`, 初始值为 `memory`.
- JSON 文件使用 2 空格缩进, 保持人类可读.
- arXiv ID 用作文件名时将 `/` 替换为 `_`.
- 新增字段必须保持可选, 读取旧文件时应提供默认值.
- 文件中不得写入 API key, 邮箱授权码或其他 secret 原文.

## Papers

单篇论文存储在 `data/papers/items/{ARXIV_ID}.json`, 每日列表存储在 `data/papers/by_date/YYYY-MM-DD.json`.

单篇对象字段:

```json
{
  "arxiv_id": "2607.00001",
  "title": "Paper title",
  "authors": ["Author A", "Author B"],
  "abstract": "Paper abstract",
  "arxiv_url": "https://arxiv.org/abs/2607.00001",
  "pdf_url": "https://arxiv.org/pdf/2607.00001",
  "source_email_id": "message-id",
  "ingested_at": "2026-07-02T08:00:00+08:00"
}
```

兼容策略:

- `authors` 缺失时按空数组读取.
- `source_email_id` 和 `ingested_at` 缺失时按空字符串读取.
- `by_date` 文件是论文对象数组, 同一 arXiv ID 重复导入时以后导入记录覆盖旧记录.

## Recommendations

推荐 Markdown 存储在 `data/recommendations/YYYY-MM-DD.md`, 结构化 JSON 存储在 `data/recommendations/YYYY-MM-DD.json`.

JSON 字段:

```json
{
  "date": "2026-07-02",
  "items": [
    {
      "rank": 1,
      "arxiv_id": "2607.00001",
      "title": "Paper title",
      "recommendation_level": "high",
      "reason": "Why this paper matters",
      "preference_rationale": "Optional preference match"
    }
  ]
}
```

兼容策略:

- `date` 必须等于文件名日期.
- `items` 必须是非空数组.
- `rank`, `arxiv_id`, `title`, `recommendation_level` 和 `reason` 是必需字段.
- `preference_rationale` 是可选字段.
- 当 LLM 未返回可解析 JSON 时, 系统写入 fallback JSON, `recommendation_level` 为 `unknown`, 并可包含顶层 `parse_error`.

## Reading State

阅读状态存储在 `data/reading_state/YYYY-MM-DD.json`.

v1.0 写入格式:

```json
{
  "date": "2026-07-02",
  "items": [
    {
      "arxiv_id": "2607.00001",
      "title": "Paper title",
      "recommended": true,
      "selected": true,
      "summarized": true,
      "skipped": false,
      "feedback_added": false,
      "updated_at": "2026-07-02T10:00:00+08:00"
    }
  ]
}
```

兼容策略:

- 读取逻辑兼容旧版顶层数组格式.
- 除 `arxiv_id` 外, 布尔字段缺失时按 `false` 读取.
- `title` 和 `updated_at` 缺失时按空字符串读取.
- `selected`, `summarized`, `skipped` 和 `feedback_added` 可以由 CLI 多次幂等更新.

## Summaries, Texts And PDFs

- PDF 文件: `data/pdfs/{ARXIV_ID}.pdf`.
- 正文文本: `data/texts/{ARXIV_ID}.txt`.
- 总结文件: `data/summaries/{ARXIV_ID}.md`.

总结 Markdown 以论文标题作为一级标题:

```markdown
# Paper title

Summary body.
```

兼容策略:

- 已有 summary 默认跳过, 除非传入 `--force`.
- `ask`, `ask-date` 和 `compare` 只读取本地正文和索引, 不自动下载 PDF.
- 缺少正文时输出短错误, 提示先运行 `summarize`.

## Search Index

本地检索索引存储在 `data/search_index/{ARXIV_ID}.json`.

```json
{
  "schema_version": 1,
  "arxiv_id": "2607.00001",
  "source": "data/texts/2607.00001.txt",
  "chunk_size": 1200,
  "chunks": [
    {
      "index": 0,
      "text": "Chunk text"
    }
  ]
}
```

兼容策略:

- 当前 `schema_version` 固定为 `1`.
- `chunks` 不是数组时按空列表处理.
- 读取时只使用包含 `index` 和 `text` 的 chunk.
- 索引已存在时默认跳过, 需要重建时使用 `--force-index`.

## Daily Reports

每日报告存储在 `data/reports/YYYY-MM-DD.md`.

v1.0 报告应包含:

- 论文总数和推荐文件路径.
- reading state 摘要.
- high / medium / low / unknown 推荐数量.
- `Paper Status Labels`.
- 已总结论文, 已建立索引论文和未处理推荐.
- 推荐但没有正文, 有正文但没有索引, 已总结但未反馈.
- 可复制的下一步命令.

兼容策略:

- 报告是派生文件, 可由 `paper-pilot daily --date YYYY-MM-DD --steps report` 重新生成.
- 桌面端第一阶段只读取报告和源 JSON, 不把报告当作唯一数据源.

## Preference And Feedback

偏好文件存储在 `memory/preference.md`, 反馈日志存储在 `memory/feedback_log.md`.

反馈日志格式:

```markdown
# 反馈记录

## 2026-07-02T10:00:00+08:00

- arXiv ID: 2607.00001
- 反馈: useful evidence
```

兼容策略:

- 反馈读取逻辑按 `## timestamp`, `- arXiv ID:` 和 `- 反馈:` 解析.
- 旧日志中不能解析的自由文本应保留, 不应自动删除.
- `feedback --dry-run` 不写日志, 不改偏好, 不调用 LLM.
- 缺少 `PAPER_PILOT_API_KEY` 时, `feedback` 只写本地日志并提示偏好文档未更新.

## CLI Error Output Contract

v1.0 常见错误统一为短消息, 默认不暴露 traceback.

- 命令失败输出一行或少量几行中文短消息.
- 错误消息应包含可恢复动作, 例如先运行 `ingest`, `summarize`, `mailboxes` 或设置 `PAPER_PILOT_API_KEY`.
- `doctor` 输出顶部必须包含 `Status: OK`, `Status: WARN` 或 `Status: ERROR`.
- 只有显式调试场景才需要查看底层 traceback.
