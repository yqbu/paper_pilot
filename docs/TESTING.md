# Testing Guide

## Desktop Optional Smoke Test

Tauri 桌面端属于 v1.1 可选原型, 不作为 v1.0 CLI 的默认验收门槛. 桌面端验证步骤记录在 `docs/DESKTOP_SMOKE_TESTING.md`.

最小检查命令:

```powershell
cd desktop
npm.cmd install
npm.cmd run build
cargo check --manifest-path src-tauri/Cargo.toml
```

完成桌面检查后仍需回到项目根目录运行:

```powershell
.venv\Scripts\python.exe -m pytest
```

本文档记录 Paper Pilot 的测试约定, 尤其是人工测试使用的日期数据.

## 日期约定

在新的 arXiv 邮件到达并完成导入之前, 后续人工测试, smoke test 和真实链路测试统一优先使用:

```text
2026-07-02
```

原因: 2026-07-03 之后的邮件尚未收到, 使用当天或未来日期会导致没有当天论文, 影响判断.

## 单元测试

单元测试不应依赖真实邮箱, 真实 API key, 真实 PDF 下载或真实当前日期.

运行命令:

```powershell
.venv\Scripts\python.exe -m pytest
```

## v1.0 Smoke Test 清单

v1.0 smoke test 以 CLI 稳定为主. 除非正在验证真实 IMAP 或 LLM 链路, 否则测试不得依赖真实邮箱, 真实 API key, 真实当前日期或联网检索.

基础检查:

- [ ] 运行 `.venv\Scripts\python.exe -m pytest`, 全量测试通过.
- [ ] 运行 `paper-pilot doctor --date 2026-07-02`, 输出顶部包含 `Status: OK`, `Status: WARN` 或 `Status: ERROR`.
- [ ] `doctor` 只显示 `PAPER_PILOT_API_KEY` 和 `PAPER_PILOT_EMAIL_PASSWORD` 的已设置/缺失状态, 不打印 secret 原文.
- [ ] `config.example.yaml` 不包含 API key, 邮箱授权码, `sk-` token 或个人 secret.

每日 CLI 闭环:

- [ ] `paper-pilot list --date 2026-07-02` 能列出已导入论文, 或清楚提示没有论文.
- [ ] `paper-pilot ingest --source imap --date 2026-07-02 --limit 50 --mail-limit 100` 只导入目标日期邮件中的论文.
- [ ] `paper-pilot daily --date 2026-07-02` 只运行非交互准备步骤, 生成或更新推荐, reading state, 索引和 report.
- [ ] `paper-pilot daily --date 2026-07-02 --skip-existing-recommendation` 不重跑已存在推荐.
- [ ] `paper-pilot daily --date 2026-07-02 --force-index` 可重建本地索引.
- [ ] `data/reports/2026-07-02.md` 包含推荐等级统计, `Paper Status Labels`, 已总结论文, 已建立索引论文和下一步命令.
- [ ] `paper-pilot review --date 2026-07-02 --select high --yes` 能非交互处理高优先级论文, 不自动记录主观反馈.
- [ ] `paper-pilot review --date 2026-07-02` 交互式模式仍能按编号, arXiv ID 或推荐等级选择论文.
- [ ] `paper-pilot ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"` 输出 `Sources:`.
- [ ] `paper-pilot compare --date 2026-07-02 --select summarized` 输出结构化 Markdown, 缺正文时短错误退出.
- [ ] `paper-pilot feedback-status --limit 10` 只读取本地 `memory/`, 不联网, 不调用 LLM.

数据格式冻结:

- [ ] `data/papers/items/*.json` 和 `data/papers/by_date/YYYY-MM-DD.json` 符合 `docs/DATA_FORMATS.md`.
- [ ] `data/recommendations/YYYY-MM-DD.json` 包含 `date` 和非空 `items`, 推荐项保留必需字段, `preference_rationale` 仍为可选字段.
- [ ] `data/reading_state/YYYY-MM-DD.json` 使用顶层 `date` + `items` 写入格式, 读取逻辑仍兼容旧顶层数组.
- [ ] `data/search_index/*.json` 使用 `schema_version: 1`, `chunks` 项包含 `index` 和 `text`.
- [ ] `memory/feedback_log.md` 保留 `## timestamp`, `- arXiv ID:` 和 `- 反馈:` 结构.

错误输出:

- [ ] 缺少 API key 时, `recommend` 输出设置 `PAPER_PILOT_API_KEY` 的短提示.
- [ ] 缺少本地正文时, `ask`, `ask-date` 和 `compare` 提示先运行 `summarize`, 不打印 `Traceback`.
- [ ] `review --select high` 未传 `--yes` 时短错误退出, 不误执行.
- [ ] `daily --steps review` 提示 daily 不运行交互式 review.
- [ ] IMAP 文件夹失败时提示先运行 `paper-pilot mailboxes`.

桌面端前置约束:

- [ ] v1.0 不新增 PySide6, Tauri, Rust, Node 或前端构建链为默认依赖.
- [ ] v1.0 不引入远程数据库.
- [ ] v1.0 不默认联网检索, 不默认下载 PDF, 不默认调用 LLM, 除非用户显式运行对应 CLI 命令.
- [ ] 桌面端规划只写入 `docs/DESKTOP_APP_PLAN.md`, 不影响现有 CLI 安装和 pytest.

`ask` 引用输出应由单元测试覆盖:

- `PaperAnswerer.answer` 返回回答正文后追加 `Sources:`.
- `paper-pilot ask ID QUESTION` 不改变基本用法, 输出本地文本来源路径和引用片段.
- `PaperAnswerer.answer_many` 支持跨多个本地正文文件检索并输出来源.
- `paper-pilot ask-date --date YYYY-MM-DD QUESTION` 只使用本地正文文件, 不默认联网检索.
- `paper-pilot ask-date --date YYYY-MM-DD --select high QUESTION` 应按推荐等级, reading state 状态或 arXiv ID 子集筛选本地正文.
- `paper-pilot compare ID1 ID2` 和 `paper-pilot compare --date YYYY-MM-DD --select high` 应输出结构化 Markdown 对比, 且不下载 PDF, 不联网.
- `LocalSearchIndex` 构建 `data/search_index/*.json`, `IndexedFileSearchRetriever` 优先读取索引.
- `paper-pilot index --date YYYY-MM-DD` 应构建当天已有正文的论文索引.
- `paper-pilot daily --date YYYY-MM-DD` 应只执行非交互准备步骤, 生成 `data/reports/YYYY-MM-DD.md`, 并提示后续手动运行 `review`.
- `paper-pilot review --date YYYY-MM-DD --select high --yes` 应按推荐等级, 编号或 arXiv ID 选择论文, 批量总结并更新 reading state, 不记录主观反馈.
- `review --select` 未同时传入 `--yes` 时应输出短错误, 不进入误执行.
- `daily` 应支持 `--skip-existing-recommendation`, `--force-recommend` 和 `--force-index`, 用于重复执行时控制推荐和索引是否重建.
- 每日报告应包含 high / medium / low / unknown 推荐数量, 每篇论文状态标签, 推荐但没有正文, 有正文但没有索引, 已总结但未反馈和可复制命令.
- 每日报告应为已总结论文包含可复制的 `ask-date --select summarized` 和 `compare --select summarized` 建议命令.
- `paper-pilot doctor --date YYYY-MM-DD` 应只检查本地配置, 目录, `.env`, 环境变量存在性和日期数据文件, 不联网, 不调用 LLM, 不下载 PDF, 并输出 `Status: OK`, `Status: WARN` 或 `Status: ERROR`.
- `llm_tasks` 阶段配置应覆盖 `recommend`, `summarize`, `ask` 和 `feedback`, 未配置时回退到全局 `llm`.
- `config.example.yaml` 应存在, 展示 `llm` fallback 和 `llm_tasks` 阶段配置, 且不包含 secret.
- `paper-pilot feedback-status` 应显示 preference 摘要和最近 feedback 记录, 空日志时给出短提示, 不联网, 不调用 LLM, 不打印 secret.
- `paper-pilot feedback ID --note "..." --dry-run` 应只预览将写入的 feedback 和偏好更新输入摘要, 不写 `feedback_log.md`, 不修改 `preference.md`, 不调用 LLM.
- `paper-pilot feedback ID --note "..."` 在缺少 `PAPER_PILOT_API_KEY` 时应继续写入 feedback 日志, 并明确提示偏好文档未更新.
- 推荐 JSON 可包含可选 `preference_rationale`, 旧推荐 JSON schema 仍应兼容, Markdown 推荐报告应在存在该字段时显示偏好依据.
- `daily` 默认日期策略应通过临时配置覆盖测试, 不依赖真实当天日期.
- `daily` 错误路径应覆盖缺少日期, 未知步骤和误传 `review` 交互步骤.

## 真实链路测试

查看 2026-07-02 论文:

```powershell
paper-pilot list --date 2026-07-02
```

从 IMAP 导入 2026-07-02 邮件:

```powershell
paper-pilot ingest --source imap --date 2026-07-02 --limit 50
```

`--date` 会按邮件头日期筛选 IMAP 邮件并作为保存日期, `--limit` 表示最多导入 50 篇论文. 如需扩大邮箱扫描范围, 使用:

```powershell
paper-pilot ingest --source imap --date 2026-07-02 --limit 50 --mail-limit 100
```

生成推荐:

```powershell
paper-pilot recommend --date 2026-07-02
```

检查输出:

```text
data/recommendations/2026-07-02.md
data/recommendations/2026-07-02.json
```

运行交互式 review:

```powershell
paper-pilot review --date 2026-07-02
```

输入编号, arXiv ID 或推荐等级, 例如 `high`, 都应能选择论文. 输入无效编号或未知 arXiv ID 时应重新提示, 直接回车应结束 review. 选择多篇论文后, review 应逐篇询问反馈, 只记录有输入的论文.

运行半自动非交互 review:

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

该模式应只负责选择论文, 批量总结和更新 reading state. 已有 summary 应跳过, 单篇失败不应中断其他论文, 且不应自动写入反馈日志.

查看当天阅读状态:

```powershell
paper-pilot status --date 2026-07-02
```

执行每日非交互准备流程:

```powershell
paper-pilot daily --date 2026-07-02
```

如果需要把导入也纳入同一条命令, 使用显式步骤:

```powershell
paper-pilot daily --date 2026-07-02 --steps ingest,recommend,status,index,report --source imap
```

重复运行时可检查幂等控制:

```powershell
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot daily --date 2026-07-02 --force-recommend
paper-pilot daily --date 2026-07-02 --force-index
```

检查每日报告:

```text
data/reports/2026-07-02.md
```

报告应包含当天论文数量, 推荐文件路径, reading state 摘要, 推荐等级统计, 每篇相关论文状态标签, 已总结论文, 已建立索引论文, 未处理推荐, 推荐但没有正文, 有正文但没有索引, 已总结但未反馈和下一步建议命令. `daily` 不应自动运行 review, 后续仍由用户运行:

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

运行本地诊断:

```powershell
paper-pilot doctor --date 2026-07-02
```

检查输出应只显示 `PAPER_PILOT_API_KEY` 和 `PAPER_PILOT_EMAIL_PASSWORD` 的已设置/缺失状态, 不应打印 secret 原文.
输出顶部应包含 `Status: OK`, `Status: WARN` 或 `Status: ERROR`.

检查阅读状态:

```text
data/reading_state/2026-07-02.json
```

批量总结:

```powershell
paper-pilot summarize 2607.00001 2607.00002
```

如果需要重新生成已有总结:

```powershell
paper-pilot summarize 2607.00001 2607.00002 --force
```

构建本地检索索引:

```powershell
paper-pilot index --date 2026-07-02
```

检查输出和文件:

```text
索引已生成:
data/search_index/2607.00001.json
```

针对已总结论文提问:

```powershell
paper-pilot ask 2607.00001 "这篇论文的核心证据是什么?"
```

检查输出应包含:

```text
Sources:
```

按日期跨多篇已总结论文提问:

```powershell
paper-pilot ask-date --date 2026-07-02 "这些论文共同使用了哪些检索证据?"
paper-pilot ask-date --date 2026-07-02 --select high "这些高优先级论文共同使用了哪些证据?"
paper-pilot ask-date --date 2026-07-02 --select summarized "这些已总结论文有哪些共同局限?"
```

检查输出应包含:

```text
Sources:
```

对比多篇本地论文:

```powershell
paper-pilot compare 2607.00001 2607.00002
paper-pilot compare --date 2026-07-02 --select high
```

输出应包含 `## 方法`, `## 证据`, `## 数据集`, `## 局限`, `## 可复现性` 和 `## 适合后续阅读的理由`. 缺少本地正文时应短错误退出, 不应暴露 traceback.

检查偏好和反馈状态:

```powershell
paper-pilot feedback-status --limit 10
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文" --dry-run
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文"
```

`feedback-status` 应只读取本地 `memory/preference.md` 和 `memory/feedback_log.md`. `feedback --dry-run` 不应写入 feedback 日志, 不应修改 preference, 不应调用 LLM.

## 判断规则

- `没有论文` 在 2026-07-03 或之后日期上不一定是 bug.
- 如果 `2026-07-02` 没有论文, 优先检查是否已经导入该日期邮件.
- CLI 常见错误应输出用户可理解的短消息.
- IMAP 导入时 `--date` 应筛选邮件日期, `--limit` 限制导入论文篇数, `--mail-limit` 限制检查的邮件封数.
- 推荐 JSON 结构错误应指出具体字段, 例如缺少 `reason` 或 `items` 为空.
- PDF 下载失败应包含 arXiv ID, PDF URL 和可重试命令.
- IMAP 文件夹失败应提示先运行 `paper-pilot mailboxes`.
- 只有在显式调试场景中才需要查看 traceback.
- `ask` 输出应包含回答正文和本地 `Sources:` 区块, 且不应默认联网检索.
- `ask-date` 应使用 `--date 2026-07-02` 做真实链路检查, 且只检索该日期已有本地正文的论文.
- `ask-date --select` 应支持推荐等级, `selected`, `summarized`, `indexed`, `feedback`, `skipped`, 编号和 arXiv ID 子集.
- `compare` 应只使用本地正文和本地索引, 不下载 PDF, 不默认联网, 缺正文时输出短消息.
- `index` 应跳过没有本地正文的论文, 不下载 PDF, 不调用 LLM, 不默认联网.
- `index` 已有本地索引时默认跳过, 如需重建应使用 `--force-index`.
- `daily` 应继续显式使用 `--date 2026-07-02` 做真实链路检查. 只有配置了 `automation.default_date` 或显式 `automation.date_strategy: "today"` 时, 才允许省略 `--date`.
- `daily` 和每日报告应提示 `paper-pilot review --date 2026-07-02 --select high --yes`, 但不应默认执行 review.
- 自动化调度只验证 CLI 命令和文档模板, 不创建真实 Windows Task Scheduler, cron 或 systemd timer.
- `doctor` 只做本地文件和环境检查, 不得联网, 不得调用 LLM, 不得下载 PDF.
- `config.example.yaml` 不应包含 API key, 邮箱授权码, `sk-` token 或个人 secret.
- `feedback-status` 和 `feedback --dry-run` 只做本地检查或预览, 不得联网, 不得调用 LLM, 不得打印 secret.
- 缺少 `PAPER_PILOT_API_KEY` 时, `feedback` 应只写本地日志并提示偏好文档未更新.
