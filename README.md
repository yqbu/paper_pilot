# Paper Pilot

## Project Docs

- [Roadmap](docs/ROADMAP.md)
- [Changelog](docs/CHANGELOG.md)
- [Testing Guide](docs/TESTING.md)
- [Local Data Formats](docs/DATA_FORMATS.md)
- [v1.0 Release Checklist](docs/V1_0_RELEASE_CHECKLIST.md)
- [Vector DB Evaluation](docs/VECTOR_DB_EVALUATION.md)
- [Automation Scheduling](docs/AUTOMATION_SCHEDULING.md)
- [Desktop App Plan](docs/DESKTOP_APP_PLAN.md)
- [Integration Snapshot](docs/INTEGRATION_SNAPSHOT.md)

Paper Pilot 是一个本地命令行论文助手, 用于读取 arXiv 邮件订阅, 根据本地阅读偏好推荐论文, 并对选中的论文下载 PDF 后生成深度总结.

## 安装

```powershell
D:\CodeProgramming\Miniforge3\python.exe -m pip install -e .[dev]
```

## 初始化

```powershell
paper-pilot init
```

初始化会创建:

```text
config.yaml
.env
data/
memory/preference.md
memory/feedback_log.md
```

## 配置

`config.yaml` 放非敏感配置. 可先复制并改写 [config.example.yaml](config.example.yaml):

```yaml
llm:
  base_url: "https://api.example.com/v1"
  model: "your-default-model"
  reasoning_effort: "medium"
  thinking: false

llm_tasks:
  recommend:
    model: "your-fast-or-flash-model"
    reasoning_effort: "low"
    thinking: false
  summarize:
    model: "your-pro-model"
    reasoning_effort: "high"
    thinking: true
  ask:
    model: "your-pro-model"
    reasoning_effort: "high"
    thinking: true
  feedback:
    model: "your-fast-or-flash-model"
    reasoning_effort: "low"
    thinking: false

email:
  imap_host: "imap.qq.com"
  imap_port: 993
  username: "your@qq.com"
  mailbox: "论文推荐"
  arxiv_sender_hint: "arxiv"

storage:
  data_dir: "data"
  memory_dir: "memory"

features:
  web_search: false

automation:
  date_strategy: "required"
  default_date:
  daily_steps: "recommend,status,index,report"
```

`llm` 是默认 fallback. `llm_tasks` 可按阶段覆盖模型和额外请求参数, 当前阶段内置使用 `recommend`, `summarize`, `ask` 和 `feedback`. 某个任务没有配置时会回退到 `llm`.

`.env` 放敏感信息:

```text
PAPER_PILOT_API_KEY=你的大模型 API key
PAPER_PILOT_EMAIL_PASSWORD=你的 QQ 邮箱 IMAP 授权码
```

## v1.0 每日使用流程

以下流程是 v1.0 推荐的稳定 CLI 闭环. 真实链路 smoke test 优先继续使用 `2026-07-02`, 避免因为当天邮件未导入而误判.

1. 检查本地配置和日期数据.

```powershell
paper-pilot doctor --date 2026-07-02
```

2. 导入当天 arXiv 邮件. IMAP 会按邮件头日期筛选, 手动模式适合先保存邮件文本后导入.

```powershell
paper-pilot ingest --source imap --date 2026-07-02 --limit 50 --mail-limit 100
paper-pilot ingest --source manual --file path/to/email.txt --date 2026-07-02
```

3. 执行每日非交互准备流程. 默认步骤为 `recommend,status,index,report`, 不会自动运行 review.

```powershell
paper-pilot daily --date 2026-07-02
```

需要把导入纳入同一条命令时显式传入步骤:

```powershell
paper-pilot daily --date 2026-07-02 --steps ingest,recommend,status,index,report --source imap --limit 50 --mail-limit 100
```

4. 查看推荐和 reading state.

```powershell
paper-pilot list --date 2026-07-02
paper-pilot status --date 2026-07-02
```

5. 批量处理高优先级论文. 非交互 review 只选择, 总结并更新 reading state, 不会自动写主观反馈.

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

如需逐篇确认和记录反馈, 使用交互式模式:

```powershell
paper-pilot review --date 2026-07-02
```

6. 对已总结论文做本地问答和对比. 这些命令默认只读本地正文和本地索引, 不联网, 不下载 PDF.

```powershell
paper-pilot ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"
paper-pilot compare --date 2026-07-02 --select summarized
```

7. 记录偏好反馈并查看本地反馈状态.

```powershell
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文"
paper-pilot feedback-status --limit 10
```

8. 重复执行时使用幂等控制. 已有推荐可跳过, 需要重建推荐或索引时显式强制.

```powershell
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot daily --date 2026-07-02 --force-recommend
paper-pilot daily --date 2026-07-02 --force-index
```

v1.0 本地文件格式已冻结在 [Local Data Formats](docs/DATA_FORMATS.md). 新字段应保持可选, 旧 JSON 和旧 Markdown 日志不得被破坏. CLI 常见错误默认输出中文短消息和可恢复动作, 不显示长 traceback.

## 常用命令

手动导入 arXiv 邮件文本:

```powershell
paper-pilot ingest --source manual --file path/to/email.txt --date 2026-07-02
```

从 QQ 邮箱 IMAP 读取:

```powershell
paper-pilot ingest --source imap --date 2026-07-02
```

IMAP 来源下, `--date` 会筛选邮件头日期并作为保存日期. `--limit` 限制导入论文篇数, `--mail-limit` 限制最多检查最近多少封邮件:

```powershell
paper-pilot ingest --source imap --date 2026-07-02 --limit 50 --mail-limit 100
```

列出 QQ 邮箱 IMAP 文件夹名:

```powershell
paper-pilot mailboxes
```

查看某天论文:

```powershell
paper-pilot list --date 2026-07-02
```

生成推荐:

```powershell
paper-pilot recommend --date 2026-07-02
```

交互式阅读推荐:

```powershell
paper-pilot review --date 2026-07-02
```

在 review 中可以输入编号, arXiv ID 或推荐等级, 例如 `high`.
选择多篇论文时, review 会逐篇询问反馈, 直接回车可跳过当前论文.

半自动非交互 review 适合每日推荐后批量处理高优先级论文:

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

`--select` 复用交互式 review 的选择语义, 支持推荐等级, arXiv ID, 编号或逗号组合. `--yes` 表示确认非交互执行. 该模式只选择论文, 批量总结并更新 reading state, 不会自动写入主观反馈.

查看当天阅读状态:

```powershell
paper-pilot status --date 2026-07-02
```

执行每日非交互准备流程:

```powershell
paper-pilot daily --date 2026-07-02
```

默认步骤来自 `automation.daily_steps`, 初始值为 `recommend,status,index,report`. 如需把导入也放进同一条命令, 显式传入步骤和来源:

```powershell
paper-pilot daily --date 2026-07-02 --steps ingest,recommend,status,index,report --source imap
```

手动邮件导入也可以由 daily 串联:

```powershell
paper-pilot daily --date 2026-07-02 --steps ingest,recommend,status,index,report --source manual --file path/to/email.txt
```

已有推荐文件时可跳过 recommend, 或显式强制重跑 recommend / index:

```powershell
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot daily --date 2026-07-02 --force-recommend
paper-pilot daily --date 2026-07-02 --force-index
```

`daily` 会生成 `data/reports/YYYY-MM-DD.md`, 汇总当天论文数量, 推荐文件, reading state, 推荐等级统计, 每篇相关论文状态标签, 已总结论文, 已建立索引论文, 推荐但没有正文的论文, 有正文但没有索引的论文, 已总结但未反馈的论文和下一步命令. 它不会自动运行 review, 准备完成后可继续手动运行半自动 review:

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

检查本地环境和某天数据完整性:

```powershell
paper-pilot doctor --date 2026-07-02
```

`doctor` 只检查本地配置, 目录, `.env` 存在性, 环境变量是否设置以及日期数据文件完整性. 它不会联网, 不调用 LLM, 不下载 PDF, 也不会打印 API key 或邮箱授权码.
输出顶部会给出 `Status: OK`, `Status: WARN` 或 `Status: ERROR`. `ERROR` 表示配置或关键本地数据阻塞, `WARN` 表示推荐, reading state, summary, text, index 或 report 等可修复缺口.

总结选中的论文:

```powershell
paper-pilot summarize 2501.01234
```

为已总结论文构建本地检索索引:

```powershell
paper-pilot index --date 2026-07-02
```

也可以按 arXiv ID 构建:

```powershell
paper-pilot index 2501.01234
```

索引已存在时默认跳过, 如需重建可传入:

```powershell
paper-pilot index 2501.01234 --force-index
```

针对已总结论文提问:

```powershell
paper-pilot ask 2501.01234 "这篇论文的方法和 RAG 有什么关系?"
```

`ask` 输出会包含回答正文和 `Sources:` 区块, 其中列出本地检索片段和来源文件路径.

按日期跨多篇已总结论文提问:

```powershell
paper-pilot ask-date --date 2026-07-02 "这些论文共同使用了哪些检索证据?"
```

`ask-date` 只检索当天已存在的本地论文正文文件, 不会默认联网检索. 可用 `--select` 限定推荐等级, reading state 状态, 编号或 arXiv ID 子集:

```powershell
paper-pilot ask-date --date 2026-07-02 --select high "这些高优先级论文共同使用了哪些证据?"
paper-pilot ask-date --date 2026-07-02 --select summarized "这些已总结论文有哪些共同局限?"
paper-pilot ask-date --date 2026-07-02 --select 2607.00001,2607.00002 "这两篇论文有什么共同点?"
```

对比多篇本地论文:

```powershell
paper-pilot compare 2607.00001 2607.00002
paper-pilot compare --date 2026-07-02 --select high
```

`compare` 优先使用本地索引和正文, 输出包含方法, 证据, 数据集, 局限, 可复现性和适合后续阅读理由的 Markdown. 缺少本地正文时会短错误退出, 不下载 PDF, 不联网.

记录反馈:

```powershell
paper-pilot feedback 2501.01234 --note "喜欢这种偏系统实现的 agent memory 论文"
```

预览反馈和偏好更新输入, 但不写入本地文件, 不调用 LLM:

```powershell
paper-pilot feedback 2607.00001 --note "喜欢这类有可复现实验的论文" --dry-run
```

查看本地偏好摘要和最近反馈:

```powershell
paper-pilot feedback-status
paper-pilot feedback-status --limit 10
```

`feedback` 会把时间, arXiv ID 和 note 写入 `memory/feedback_log.md`. 如果已设置 `PAPER_PILOT_API_KEY`, 正式反馈会尝试通过 feedback 阶段模型更新 `memory/preference.md`; 未设置时只记录本地 feedback, 并提示偏好文档未更新. 推荐 JSON 可能包含可选 `preference_rationale`, Markdown 推荐报告会在存在该字段时显示偏好依据.

## 当前边界

- 推荐阶段只使用题目, 作者和摘要.
- 深度总结阶段才下载 PDF 并提取正文.
- 问答阶段默认使用本地论文正文, `--web` 才启用联网检索.
- v0.4 使用本地 JSON 文件索引和文本切片检索, Chroma 或 LanceDB 只作为后续可选依赖评估, 不属于必需依赖.
- `ask-date --select` 和 `compare` 只使用本地论文正文和本地索引, 不自动下载正文.
- `daily` 只自动执行非交互准备步骤, 不创建系统计划任务, 不默认联网检索, 不自动运行交互式 `review`.
- `doctor` 只做本地诊断, 不联网, 不调用 LLM, 不下载 PDF.
