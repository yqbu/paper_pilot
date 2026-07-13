# Changelog

本文档记录 Paper Pilot 的用户可见变化和版本计划. 格式参考 Keep a Changelog, 但版本号以项目路线阶段为准.

## Unreleased

### Added

- 新增 `desktop/` 可选 Tauri + Vue 3 + TypeScript + Element Plus 桌面原型工作区, 包含 Dashboard, 每日论文列表, 阅读工作台, 偏好与反馈, 设置与 doctor 页面.
- 新增 Rust Tauri command, 可只读加载本地日期快照并通过白名单执行 `doctor`.
- 新增 `docs/DESKTOP_SMOKE_TESTING.md`, 记录桌面原型的 npm, Vite, cargo 和手动 smoke test.
- 桌面端新增系统文件夹选择器, 项目目录校验, 白名单 CLI 动作确认执行, ask-date / compare / feedback dry-run 桥接.
- 桌面端新增项目准备, 每日流程和命令中心页面, 将 CLI 的公开命令覆盖到 GUI 表单中.
- 命令中心覆盖 `init`, `ingest`, `mailboxes`, `list`, `recommend`, `status`, `daily`, `doctor`, `summarize`, `index`, `review`, `ask`, `ask-date`, `compare`, `feedback` 和 `feedback-status`.
- 桌面命令面板新增完整命令预览, 复制命令, 确认执行, 禁用原因和 stdout/stderr 输出展示.
- 桌面端新增 Rust 单测覆盖 CLI 白名单和 `review --yes` 非交互约束.
- 新增论文库中心桌面界面, 使用亮色柔和三栏工作台: 左侧库视图, 中央论文卡片, 右侧论文详情.
- 新增 `LibraryShell`, `LibrarySidebar`, `LibraryToolbar`, `PaperList`, `PaperCard`, `PaperDetailPanel` 和 `ActionResultDrawer` 组件.
- 新增 `libraryModel` 和 `useLibraryState`, `usePaperActions`, 将论文筛选, 选择和应用动作映射从界面组件中拆出.

- 新增 `docs/DATA_FORMATS.md`, 冻结 v1.0 本地数据文件格式, 覆盖 papers, recommendations, reading state, summaries, texts, search_index, reports, preference 和 feedback_log.
- 新增 `docs/V1_0_RELEASE_CHECKLIST.md`, 记录 v1.0 收尾 smoke test 命令, 真实链路结果和已知非阻塞缺口.
- 新增 `docs/superpowers/plans/2026-07-05-tauri-desktop-prototype.md`, 准备 v1.1 Tauri + Vue + Element Plus 桌面原型实施计划.
- README 新增 v1.0 每日使用流程, 从 doctor, ingest, daily, review 到 ask-date, compare, feedback 和 feedback-status.
- `docs/TESTING.md` 新增 v1.0 smoke test 清单, 覆盖 CLI 闭环, 数据格式冻结, 短错误输出, secret 不泄露和桌面端前置约束.
- 新增 `docs/ROADMAP.md`, 固化 v0.2 到 v0.5 的后续开发路线.
- 新增 `docs/TESTING.md`, 固化人工测试和真实链路测试优先使用 `2026-07-02`.
- README 增加项目文档入口.
- 增加推荐 JSON schema, review 输入重试, PDF 下载失败和 IMAP 文件夹提示的 pytest 覆盖.
- 新增 `paper-pilot status --date YYYY-MM-DD`, 汇总当天阅读状态并列出未读/未处理推荐.
- 增加 `status` 命令和 summary 路径输出的 pytest 覆盖.
- 增加 `review` 按推荐等级快速选择的 pytest 覆盖.
- 增加 `review` 多篇论文逐篇反馈的 pytest 覆盖.
- 增加 `ask` 来源输出的 pytest 覆盖, 回答会附带本地检索片段和来源文件路径.
- 新增 `paper-pilot ask-date --date YYYY-MM-DD QUESTION`, 支持按日期跨多篇本地论文正文问答.
- 增加 `PaperAnswerer.answer_many` 和 `ask-date` 的 pytest 覆盖.
- 新增 `paper-pilot index`, 支持按 arXiv ID 或 `--date YYYY-MM-DD` 构建本地 JSON 检索索引.
- 增加本地索引构建, 索引优先检索和缺索引回退检索的 pytest 覆盖.
- 新增 `docs/VECTOR_DB_EVALUATION.md`, 记录 Chroma 和 LanceDB 的可选依赖评估.
- 新增 `paper-pilot daily`, 串联每日非交互准备步骤, 支持 `--date YYYY-MM-DD` 和 `--steps ingest,recommend,status,index,report`.
- 新增 `data/reports/YYYY-MM-DD.md` 每日报告, 汇总论文数量, 推荐文件, reading state, 已总结论文, 已建立索引论文, 未处理推荐和下一步命令.
- 新增 `automation.date_strategy`, `automation.default_date` 和 `automation.daily_steps` 配置, 用于控制 daily 的默认日期和默认步骤.
- 增加 `daily` 命令, 每日报告, 默认日期策略和错误路径的 pytest 覆盖.
- 新增 `docs/AUTOMATION_SCHEDULING.md`, 记录 Windows Task Scheduler, cron, systemd timer 和外部调度器评估.
- 新增 `llm_tasks` 阶段级 LLM 配置, 支持 `recommend`, `summarize`, `ask` 和 `feedback` 分别覆盖模型, `reasoning_effort`, `thinking` 和 `extra_body`.
- 新增 `paper-pilot daily --skip-existing-recommendation`, `--force-recommend` 和 `--force-index`, 用于控制每日流程的推荐和索引幂等行为.
- 新增 `paper-pilot doctor`, 用于本地检查配置, 目录, `.env`, secret 环境变量存在性和指定日期数据完整性.
- 增加阶段级 LLM fallback, daily skip/force, report 质量分区和 doctor 诊断的 pytest 覆盖.
- 新增 `paper-pilot review --date YYYY-MM-DD --select high --yes`, 支持半自动非交互选择和批量总结.
- 新增每日报告的 `Paper Status Labels` 分区, 标注 recommended, selected, summarized, indexed, feedback 和 skipped.
- 新增 `config.example.yaml`, 展示全局 `llm` fallback 和 `llm_tasks` 阶段配置, 不包含敏感字段.
- 增加非交互 review, 半自动 review 建议命令, 报告状态标签, doctor OK/WARN/ERROR 和配置示例的 pytest 覆盖.
- 新增 `paper-pilot compare`, 支持按 arXiv ID 或 `--date` + `--select` 对比多篇本地论文.
- 增加 `ask-date --select`, 可按推荐等级, selected, summarized, indexed, feedback, skipped, 编号或 arXiv ID 子集提问.
- 增加 ask-date 筛选, compare, 缺正文短错误和每日报告 v0.8 建议命令的 pytest 覆盖.
- 新增 `paper-pilot feedback-status`, 用于查看本地 preference 摘要和最近 feedback 记录摘要.
- 新增 `paper-pilot feedback ID --note "..." --dry-run`, 可预览将写入的 feedback 记录和偏好更新输入摘要, 但不写文件, 不调用 LLM.
- 推荐 JSON 新增可选 `preference_rationale` 字段, Markdown 推荐报告会在存在该字段时显示偏好依据.
- 增加 feedback-status, feedback dry-run, 正常反馈后状态可见, 推荐偏好依据字段和短错误输出的 pytest 覆盖.
- 新增 `docs/DESKTOP_APP_PLAN.md`, 记录 v1.1 桌面原型和 v2.0 桌面化发布路线.

### Changed

- CLI 常见错误输出统一为中文短消息, `review --select` 误用, 缺少本地正文, ask-date / compare 选择失败和反馈读取失败等路径默认不暴露长 traceback.
- `docs/DESKTOP_APP_PLAN.md` 明确 v1.1/v2.0-preview 分阶段路线, 技术路线收敛为 Rust + Tauri + Vue 3 + TypeScript + Element Plus, PySide6 仅保留为历史评估路线.
- `docs/DESKTOP_APP_PLAN.md` 将桌面端第一阶段定位更新为完整 CLI GUI 外壳, 明确第一阶段仍复用 CLI 和本地文件, 不重写业务逻辑.
- Tauri CLI 桥接白名单从少数常用命令扩展为全部公开 CLI 命令, 且桌面端拒绝缺少 `--yes` 的 `review`.
- 桌面端默认入口从命令/流程分组改为论文库应用, 主界面使用“生成摘要”, “构建索引”, “提问”, “对比”, “反馈”等应用动作文案.
- 命令中心降级为高级工具, 命令预览默认只在高级详情或高级工具中展示.
- `docs/ROADMAP.md` 将 v1.0 稳定版准备标记为可落地收尾阶段, 并细化 v1.1 桌面原型与 v2.0-preview 桌面化发布计划.
- 推荐 JSON 校验更严格, 会检查 `date`, `items`, `rank`, `arxiv_id`, `title`, `recommendation_level` 和 `reason`.
- `review` 输入无效编号或未知 arXiv ID 后会重新提示, 直接回车仍表示跳过选择并结束 review.
- `summarize` 和 `review` 在总结成功或跳过已有总结后输出对应 summary 文件路径.
- `review` 选择提示支持输入推荐等级, 例如 `high`, 用于一次选择所有同等级推荐.
- `review` 对多篇选中论文逐篇询问反馈, 只给实际填写反馈的论文更新 reading state.
- `ask` 输出现在会在回答正文后追加 `Sources:`, 展示检索片段编号, 来源文件路径和简短片段.
- `ask-date` 复用本地文本切片检索, 跳过未生成正文的论文, 不默认联网检索.
- `ask` 和 `ask-date` 在 `data/search_index/*.json` 存在时优先使用本地索引, 没有索引时回退到正文切片检索.
- `init` 会创建 `data/reports` 目录.
- `daily` 不自动运行交互式 `review`, 只提示后续手动运行 `paper-pilot review --date YYYY-MM-DD`.
- `paper-pilot ingest --source imap --date YYYY-MM-DD` 会按邮件头日期筛选 IMAP 邮件, `--limit` 表示最多导入 N 篇论文, `--mail-limit` 表示最多检查最近 N 封邮件.
- `recommend`, `summarize`, `ask`, `ask-date` 和 `feedback` 内部会优先使用对应 `llm_tasks` 阶段配置, 未配置时保持回退到全局 `llm`.
- `daily` 的 index 步骤默认跳过已有索引, 需要重建时使用 `--force-index`.
- 每日报告增加 high / medium / low / unknown 推荐数量, 推荐但没有正文, 有正文但没有索引, 已总结但未反馈和可复制命令分区.
- `daily` 仍不默认运行 review, 但输出和每日报告会提示 `paper-pilot review --date YYYY-MM-DD --select high --yes`.
- `review --select ... --yes` 不会自动记录主观反馈, 已有 summary 会跳过, 单篇失败不会阻塞其他选中论文.
- `doctor` 输出顶部增加 `Status: OK`, `Status: WARN` 或 `Status: ERROR`, 仍只做本地检查且不打印 secret.
- 每日报告下一步命令会为已总结论文提示 `ask-date --select summarized` 和 `compare --select summarized`.
- `compare` 只使用本地正文和本地索引, 缺少正文时短错误退出, 不下载 PDF, 不默认联网.
- `feedback` 写入后会明确说明偏好文档是否已更新. 缺少 `PAPER_PILOT_API_KEY` 时只记录本地 feedback, 不调用 LLM.
- `feedback_log.md` 继续保留时间, arXiv ID 和 note, 新增读取逻辑兼容既有日志格式.
- `docs/ROADMAP.md` 增加 v1.0 稳定版, v1.1 桌面原型和 v2.0 桌面化发布的后续计划.

### Fixed

- PDF 下载失败时输出 arXiv ID, PDF URL 和可重试的 `paper-pilot summarize ID --force` 命令.
- IMAP 文件夹选择失败时提示先运行 `paper-pilot mailboxes`.
- 缺少 API key 时明确提示设置环境变量 `PAPER_PILOT_API_KEY`.
- 修正 IMAP 导入日期语义, 避免把最近多天邮件混入同一个 `--date` 的论文列表.

## v0.2-dev - 2026-07-03

### Added

- `paper-pilot review --date YYYY-MM-DD` 每日交互式阅读流程.
- 推荐结果结构化存储:
  - `data/recommendations/YYYY-MM-DD.md`
  - `data/recommendations/YYYY-MM-DD.json`
- `paper_pilot.reading_state` 模块, 存储路径为 `data/reading_state/YYYY-MM-DD.json`.
- `paper-pilot summarize ID1 ID2` 批量总结.
- `paper-pilot summarize --force` 重新生成已有总结.
- 推荐 JSON, reading state, 批量 summarize 和 review 选择解析的 pytest 覆盖.

### Changed

- 推荐 prompt 要求模型输出可解析 JSON.
- 推荐器在 JSON 解析成功时从结构化数据生成 Markdown.
- 推荐器在 JSON 解析失败时保留模型原始 Markdown 输出, 并写入 fallback JSON.
- `init` 创建 `data/reading_state` 目录.

### Fixed

- 批量总结中单篇失败不会中断全部任务.
- 已存在 summary 时默认跳过, 避免重复调用 PDF 和 LLM.
- 常见 CLI 错误输出更偏向用户可读信息.

### Verified

```powershell
.venv\Scripts\python.exe -m pytest
```

当前记录结果: 30 passed.

## v0.1.0 - 2026-07-01

### Added

- 初始本地 CLI 项目结构.
- `init`, `ingest`, `mailboxes`, `list`, `recommend`, `summarize`, `ask`, `feedback` 命令.
- QQ 邮箱 IMAP 和手动邮件文本导入.
- arXiv 邮件解析和本地 JSON 论文存储.
- DeepSeek V4 Pro 兼容配置.
- PDF 下载, 文本抽取和论文总结.
- 本地 `memory/preference.md` 偏好学习.
- 本地反馈日志.
- 基础 pytest 覆盖.
