# Paper Pilot Roadmap

## Desktop Prototype Implementation Status

- 已新增 `desktop/` 可选工作区, 使用 Rust + Tauri + Vue 3 + TypeScript + Element Plus.
- 已实现本地日期快照读取, 覆盖 papers, recommendations, reading_state, reports, summaries 和 search_index.
- 已实现 Dashboard, 每日论文列表, 阅读工作台, 偏好与反馈, 设置与 doctor 页面.
- 已新增项目准备, 每日流程和命令中心页面, 将桌面端目标从状态原型扩展为覆盖 CLI 的完整 GUI 外壳.
- 已实现 `run_doctor` Tauri command, 通过白名单 CLI 桥接调用现有 Python CLI.
- 已实现项目目录选择与校验, 以及全部公开 CLI 的确认式命令桥接: `init`, `ingest`, `mailboxes`, `list`, `recommend`, `status`, `daily`, `doctor`, `summarize`, `index`, `review`, `ask`, `ask-date`, `compare`, `feedback`, `feedback-status`.
- 桌面端 `review` 强制要求 `--yes`, 避免 GUI 启动交互式 CLI 后卡住.
- 桌面 smoke test 记录在 `docs/DESKTOP_SMOKE_TESTING.md`.

本文档用于固化 Paper Pilot 后续开发计划. 当前项目目标是保持本地 CLI 的简单性, 先把每日论文阅读闭环打磨稳定, 再逐步扩展检索, 问答和自动化能力.

## 固定测试日期

在收到新的 arXiv 邮件之前, 所有人工 smoke test, 真实链路测试和文档示例优先使用:

```powershell
--date 2026-07-02
```

不要默认使用当天日期. 单元测试应继续使用临时目录和构造数据, 不依赖真实邮箱或真实日期.

## 当前状态

v0.2 每日交互式论文阅读流程已经进入验收阶段:

- `paper-pilot recommend --date YYYY-MM-DD` 生成 Markdown 和 JSON 推荐.
- `paper-pilot summarize ID1 ID2` 支持批量总结, 默认跳过已有总结, `--force` 可重跑.
- `paper-pilot review --date YYYY-MM-DD` 支持查看推荐, 选择论文, 批量总结, 更新阅读状态, 记录反馈.
- `data/reading_state/YYYY-MM-DD.json` 存储推荐, 选择, 总结, 跳过和反馈状态.
- 当前全量测试命令为 `.venv\Scripts\python.exe -m pytest`.

## v0.2 收尾验收

目标: 确认新阅读闭环在真实本地数据上可用, 并把文档补齐.

验收步骤:

1. 使用 2026-07-02 数据查看当天论文.

```powershell
paper-pilot list --date 2026-07-02
```

2. 生成推荐并检查 Markdown 和 JSON 文件.

```powershell
paper-pilot recommend --date 2026-07-02
```

需要确认:

- `data/recommendations/2026-07-02.md` 存在.
- `data/recommendations/2026-07-02.json` 存在.
- JSON 包含 `date` 和 `items`.

3. 跑 review 主流程.

```powershell
paper-pilot review --date 2026-07-02
```

需要确认:

- 可以按编号或 arXiv ID 选择论文.
- 已存在 summary 时会跳过.
- 单篇失败不会中断其他论文.
- `data/reading_state/2026-07-02.json` 会更新.
- 有反馈输入时会写入 `memory/feedback_log.md`.

4. 运行全量测试.

```powershell
.venv\Scripts\python.exe -m pytest
```

v0.2 收尾完成条件:

- 真实链路没有未处理 traceback.
- README 已补充 `review`, 批量 `summarize`, 推荐 JSON 和 reading state 说明.
- `docs/CHANGELOG.md` 已记录 v0.2 变更.
- 全量 pytest 通过.

## v0.2.1 稳定性增强

目标: 降低日常使用中的失败成本, 让常见错误更容易恢复.

计划项:

- 推荐 JSON schema 校验更严格, 对缺字段, 类型错误, 空 `items` 给出明确提示.
- `review` 选择输入失败后允许重新输入, 而不是直接退出.
- PDF 下载失败时输出 arXiv ID, PDF URL 和可重试命令.
- IMAP 文件夹失败时提示先运行 `paper-pilot mailboxes`.
- 增加可选 `--debug` 行为, 默认隐藏 traceback, 调试时显示底层异常.
- 为上述错误路径补 pytest.

验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot review --date 2026-07-02
```

## v0.3 阅读效率功能

目标: 让每日阅读流程更像一个轻量工作台, 但不引入复杂 TUI.

计划项:

- 新增 `paper-pilot status --date YYYY-MM-DD`, 汇总当天推荐, 已选, 已总结, 跳过和反馈状态.
- `review` 完成后输出生成的 summary 路径.
- `review` 支持按推荐等级快速选择, 例如只选 `high`.
- 支持多篇论文分别记录反馈.
- 支持查看某天未读推荐.

建议测试日期:

```powershell
--date 2026-07-02
```

## v0.4 检索和问答升级

目标: 提升 `ask` 的回答质量和可追溯性.

计划项:

- 为每篇论文构建本地检索索引.
- 评估 Chroma 或 LanceDB, 保持可选依赖.
- `ask` 输出引用片段和来源位置.
- 支持跨多篇论文问答, 例如按日期提问.
- 为索引构建和问答检索补单元测试.

边界:

- 不引入远程数据库.
- 不默认联网检索.
- 不改变已有 `ask ID QUESTION` 的基本用法.

当前完成:

- `paper-pilot index` 可按 arXiv ID 或 `--date 2026-07-02` 构建 `data/search_index/*.json`.
- `ask` 输出回答正文和 `Sources:` 区块, 来源包含 chunk 编号, 本地正文路径和片段摘要.
- `paper-pilot ask-date --date YYYY-MM-DD QUESTION` 支持按日期跨多篇本地正文问答.
- `ask` 和 `ask-date` 优先使用本地索引, 缺索引时回退到正文切片检索.
- Chroma 和 LanceDB 已记录为可选后端评估, 不作为必需依赖.
- 索引构建, 索引检索, 单篇问答和跨论文问答均已有 pytest 覆盖.

## v0.5 自动化

目标: 将每日手动流程变成可重复执行的一条命令或定时任务.

计划项:

- 新增一条命令串联 ingest, recommend 和 review 前准备步骤.
- 支持配置默认日期策略, 但在测试中仍使用 2026-07-02.
- 生成每日阅读报告.
- 评估本地定时任务或外部调度方式.

当前完成:

- 新增 `paper-pilot daily`, 支持 `--date 2026-07-02` 和 `--steps ingest,recommend,status,index,report`.
- `daily` 默认执行 `recommend,status,index,report`, ingest 需要通过 `--steps` 显式开启, 并复用 `--source`, `--file` 和 `--limit`.
- `daily` 会从推荐 JSON 准备 reading state, 构建已有本地正文的检索索引, 并生成 `data/reports/YYYY-MM-DD.md`.
- 每日报告汇总当天论文数量, 推荐文件路径, reading state 摘要, 已总结论文, 已建立索引论文, 未处理推荐和下一步建议命令.
- `daily` 不自动运行交互式 `review`, 只提示后续手动运行 `paper-pilot review --date 2026-07-02`.
- 新增 `automation.date_strategy`, `automation.default_date` 和 `automation.daily_steps` 配置. 默认策略为 `required`, 因此不会在未配置时默认使用当天日期.
- 调度评估记录在 `docs/AUTOMATION_SCHEDULING.md`, 当前阶段不创建真实 Windows Task Scheduler, cron 或 systemd timer.

## v0.6 阶段级配置和诊断

目标: 让本地 CLI 更适合长期自动化运行, 同时避免把不同阶段绑死在同一个模型上.

当前完成:

- 新增 `llm_tasks` 阶段级 LLM 配置, 保留全局 `llm` 作为 fallback.
- `recommend`, `summarize`, `ask`, `ask-date` 和 `feedback` 会分别读取对应阶段配置, 未配置时保持兼容.
- `daily` 新增 `--skip-existing-recommendation`, `--force-recommend` 和 `--force-index`, 重复运行时可跳过已有推荐或索引.
- `index` 已有本地索引时默认跳过, 如需重建可传入 `--force-index`.
- 每日报告增加 high / medium / low / unknown 推荐数量, 推荐但没有正文, 有正文但没有索引, 已总结但未反馈和可复制命令.
- 新增 `paper-pilot doctor --date 2026-07-02`, 只检查本地配置, 目录, `.env`, secret 环境变量存在性和日期数据完整性.
- `doctor` 不联网, 不调用 LLM, 不下载 PDF, 不打印 API key 或邮箱授权码.
- 已补阶段级 LLM fallback, 不同阶段模型选择, daily skip/force, report 新分区和 doctor 正常/缺失路径 pytest.

验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot daily --date 2026-07-02 --force-index
paper-pilot doctor --date 2026-07-02
```

## v0.7 真实使用体验和半自动 review

目标: 在不引入复杂 TUI, 不默认联网, 不自动伪造主观反馈的前提下, 进一步压缩每日阅读流程的人工作业成本.

计划项:

- 新增非交互 review 入口, 例如 `paper-pilot review --date 2026-07-02 --select high --yes`, 支持按推荐等级或 arXiv ID 选择论文并批量总结.
- 非交互 review 只负责选择, 总结, 更新 reading state, 不自动写入主观反馈. 反馈仍需要用户显式提供.
- 保留现有交互式 `review` 行为, 不破坏编号, arXiv ID 和推荐等级输入方式.
- `daily` 仍不默认运行 review, 但每日报告和输出可以提示新的半自动 review 命令.
- `doctor` 增加简短诊断等级, 例如 OK / WARN / ERROR, 让用户快速判断是否需要处理.
- 每日报告增加每篇相关论文的状态标签, 例如 recommended, summarized, indexed, feedback.
- 增加 `config.example.yaml`, 展示 `llm` fallback 和 `llm_tasks` 阶段配置, 但不包含 secret 或具体个人授权信息.
- README 和 TESTING 增加半自动 review, doctor 等级和 `config.example.yaml` 的真实链路说明.
- 为上述行为补 pytest, 尤其覆盖非交互 review 不记录反馈, 已有 summary 跳过, 单篇失败不中断, daily 不自动触发 review, doctor 等级输出.

当前完成:

- `paper-pilot review --date 2026-07-02 --select high --yes` 已支持非交互选择, 批量总结和 reading state 更新.
- `--select` 复用编号, arXiv ID, 推荐等级和逗号组合选择语义, 未传 `--yes` 时会短错误退出.
- 非交互 review 不询问也不记录主观反馈, 已有 summary 会跳过, 单篇失败后仍保留其他论文处理结果.
- `daily` 仍不默认运行 review, 输出和每日报告会提示半自动 review 命令.
- 每日报告包含 `Paper Status Labels`, 标注 recommended, selected, summarized, indexed, feedback 和 skipped.
- `doctor` 输出 `Status: OK`, `Status: WARN` 或 `Status: ERROR`, 仍只做本地检查且不打印 secret.
- `config.example.yaml` 已补充全局 `llm` fallback 和 `llm_tasks` 示例, 不包含 API key, 邮箱授权码或具体模型名.
- README, TESTING, CHANGELOG 和 AUTOMATION_SCHEDULING 已同步 v0.7 行为.

边界:

- 不默认联网检索.
- 不自动运行交互式 review.
- 不自动记录主观反馈.
- 不引入远程数据库或新的必需重依赖.
- 不硬编码 API key, 邮箱授权码或具体模型名.
- 真实链路示例继续使用 `--date 2026-07-02`.

建议验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot doctor --date 2026-07-02
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot review --date 2026-07-02 --select high --yes
paper-pilot ask-date --date 2026-07-02 "这些论文共同使用了哪些证据?"
```

## v0.8 批量问答和论文对比

目标: 在已有本地索引基础上, 支持更高效的多论文分析.

候选计划项:

- 增强 `ask-date`, 支持按推荐等级, 已总结状态或显式 arXiv ID 子集提问.
- 新增论文对比输出模板, 帮助比较方法, 证据, 数据集, 局限和可复现性.
- 每日报告中为已总结论文生成推荐的 ask 问题.
- 保持本地 JSON 索引为默认后端, Chroma 或 LanceDB 仍只作为可选评估方向.

当前完成:

- `paper-pilot ask-date --date 2026-07-02 --select high QUESTION` 已支持按推荐等级筛选.
- `ask-date --select` 已支持 `selected`, `summarized`, `indexed`, `feedback`, `skipped`, 编号和 arXiv ID 子集.
- 未传 `--select` 时, `ask-date` 仍按原行为检索当天所有已有本地正文的论文.
- 新增 `paper-pilot compare ID1 ID2` 和 `paper-pilot compare --date 2026-07-02 --select high`.
- `compare` 输出结构化 Markdown 对比提示, 覆盖方法, 证据, 数据集, 局限, 可复现性和适合后续阅读的理由.
- `compare` 只使用本地正文和本地索引, 缺少正文时短错误退出, 不下载 PDF, 不默认联网.
- 每日报告为已总结论文增加 `ask-date --select summarized` 和 `compare --select summarized` 建议命令.
- README, TESTING 和 CHANGELOG 已同步 v0.8 行为.

验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot ask-date --date 2026-07-02 --select high "这些论文共同使用了哪些证据?"
paper-pilot compare --date 2026-07-02 --select high
```

## v0.9 偏好学习可解释化

目标: 让用户看见推荐和偏好更新为什么发生, 降低长期使用中的黑箱感.

候选计划项:

- 为反馈日志和偏好文档增加可读状态摘要.
- 在推荐报告中标出与偏好相关的理由片段.
- 提供 `paper-pilot feedback-status` 或等价命令, 查看最近反馈如何影响偏好文档.
- 增加偏好更新的 dry-run 模式, 便于检查 LLM 生成内容后再写入.

当前完成:

- 新增 `paper-pilot feedback-status`, 支持 `--limit 10`, 可查看本地 preference 摘要和最近 feedback 摘要.
- `feedback-status` 只读取本地文件, 不联网, 不调用 LLM, 不打印 secret. feedback 日志为空时会给出短提示和可复制命令.
- `paper-pilot feedback ID --note "..." --dry-run` 会展示将写入的 feedback 记录和偏好更新输入摘要, 但不写入 `feedback_log.md`, 不修改 `preference.md`, 不调用 LLM.
- `paper-pilot feedback ID --note "..."` 继续写入带时间, arXiv ID 和 note 的 feedback 日志, 并明确输出偏好文档是否已更新.
- 未设置 `PAPER_PILOT_API_KEY` 时, `feedback` 只记录本地 feedback, 不调用 LLM, 并提示偏好文档未更新.
- 推荐 JSON 保持旧 schema 兼容, 新增可选 `preference_rationale` 字段, Markdown 推荐报告会在存在该字段时显示 `偏好依据`.
- v0.9 相关 pytest 覆盖 `feedback-status`, `feedback --dry-run`, 正常反馈后状态可见, 推荐偏好依据字段和短错误输出.

建议验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot feedback-status
paper-pilot feedback-status --limit 10
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文" --dry-run
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文"
paper-pilot recommend --date 2026-07-02
```

## v1.0 稳定版准备

目标: 将 v0.2 到 v0.9 已完成的 CLI 阅读闭环固化为可长期使用的稳定版, 优先保证数据兼容, 错误可读, 文档完整和真实链路可验收.

当前完成:

- `docs/DATA_FORMATS.md` 已冻结本地数据文件格式, 覆盖 `papers`, `recommendations`, `reading_state`, `summaries`, `texts`, `search_index`, `reports`, `preference` 和 `feedback_log`.
- 数据兼容策略已明确: 新增字段保持可选, 旧 JSON 和旧 Markdown 日志不得被破坏, secret 不写入本地数据文件.
- CLI 常见错误输出继续统一为短消息, 默认不显示长 traceback, 并给出可恢复动作.
- README 已补充完整每日使用流程, 覆盖 `doctor`, `ingest`, `daily`, `review --select high --yes`, `ask-date`, `compare`, `feedback` 和 `feedback-status`.
- `docs/TESTING.md` 已增加 v1.0 smoke test 清单, 所有真实链路示例继续固定优先使用 `--date 2026-07-02`.
- `docs/CHANGELOG.md` 已记录 v1.0 发布准备的用户可见变化.

v1.0 发布边界:

- 不新增远程数据库.
- 不新增必需重依赖.
- 不默认联网检索.
- 不默认下载 PDF 或调用 LLM, 除非用户显式运行对应 CLI 命令.
- 不硬编码 API key, 邮箱授权码或具体模型名.
- 不把桌面端依赖加入默认安装路径.

建议验收命令:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot doctor --date 2026-07-02
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot review --date 2026-07-02 --select high --yes
paper-pilot ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"
paper-pilot compare --date 2026-07-02 --select summarized
paper-pilot feedback-status --limit 10
```

## v1.1 桌面应用原型

目标: 在不重写核心业务逻辑的前提下, 使用 Rust + Tauri + Vue 3 + Element Plus 让桌面端成为现有本地 CLI 和本地文件的完整 GUI 外壳, 先验证工作台体验和打包路径.

第一阶段原则:

- 桌面端只读取本地 `config.yaml`, `data/` 和 `memory/`.
- 可执行动作优先通过现有 CLI 触发, 不复制推荐, 总结, 问答, 对比和反馈核心逻辑.
- 桌面 MVP 页面包括 Dashboard, 项目准备, 每日流程, 每日论文列表, 阅读工作台, 偏好与反馈, 命令中心, 设置与 doctor.
- 命令中心作为兜底入口覆盖当前全部公开 CLI, 所有命令都要先预览再确认执行.
- 技术路线收敛到 Rust + Tauri + Vue 3 + TypeScript + Element Plus, PySide6 只保留为历史评估路线.
- 设置页只能检查 secret 是否存在, 不显示 API key 或邮箱授权码原文.
- 桌面端默认不联网, 不下载 PDF, 不调用 LLM, 除非用户显式触发与 CLI 等价的命令.
- 桌面端原型应能打开固定日期 `2026-07-02` 的本地报告, 推荐列表, reading state, summary 和 feedback 状态.

v1.1 分阶段实施:

1. Tauri 骨架: 建立 `desktop/` 可选工作区, 接入 Vue 3, TypeScript, Vite 和 Element Plus.
2. 只读数据层: Rust command 读取项目目录, `config.yaml`, `data/recommendations`, `data/reading_state`, `data/reports`, summary 存在性和 `memory/`.
3. Dashboard 和列表: Vue 页面实现统计卡片, 状态标签, 推荐等级筛选和下一步命令展示.
4. 诊断集成: 在设置与 doctor 页面展示 `paper-pilot doctor --date YYYY-MM-DD` 等价结果, 只显示 secret 存在性.
5. CLI 动作桥接: 为全部公开 CLI 生成命令或显式执行, 并用白名单限制可运行命令.
6. 完整 GUI 外壳: 增加项目准备, 每日流程和命令中心, 覆盖 CLI 全功能.
7. 原型验收: 使用 `2026-07-02` 本地数据做 smoke test, 并确认 `.venv\Scripts\python.exe -m pytest` 仍通过.

建议验收方向:

```powershell
.venv\Scripts\python.exe -m pytest
paper-pilot doctor --date 2026-07-02
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
```

## v2.0 桌面化发布

目标: 在 v1.1 原型验证后, 将桌面端提升为稳定入口之一, 同时继续保留 CLI 作为自动化和脚本入口.

v2.0-preview 计划项:

- 固定 Tauri + Vue + Element Plus 打包方式, 不并行维护 PySide6 实现.
- 明确 Python CLI 发现策略, 支持当前 venv, 用户配置路径或内置启动脚本.
- 增加桌面端端到端 smoke test, 覆盖打开项目目录, 切换日期, 查看推荐, 运行半自动 review, 查看 summary, 发起 ask-date / compare, 记录 feedback 和查看 feedback-status.
- 增加桌面端错误提示和 doctor 集成, 保持与 CLI 的短错误风格一致.
- 设计桌面端配置编辑能力, 仅编辑非 secret 配置. secret 继续通过 `.env` 或系统环境变量管理.
- 保持本地优先架构, 不引入远程数据库, 不默认联网检索, 不默认上传论文正文或偏好文档.
- 保留 CLI 全功能兼容, 桌面端不能破坏现有自动化, 定时任务和真实链路测试.

进入 v2.0-preview 的门槛:

- v1.0 CLI 全量 pytest 稳定通过.
- v1.1 Tauri 原型已验证页面结构, 本地文件读取, doctor 集成和 CLI 命令桥接.
- Vue 页面组件边界清晰, route/page 组件保持薄层, 复杂状态进入 composables.
- Rust command 白名单和 secret 不显示规则已覆盖 smoke test.

## 开发规则

- 新功能先写 pytest, 再实现.
- 所有真实链路测试优先使用 `--date 2026-07-02`.
- 不硬编码 API key 或邮箱授权码.
- 不让 CLI 常见错误直接暴露长 traceback.
- 变更完成后更新 `docs/CHANGELOG.md`.
- 重要用户可见行为变更同步更新 README.
