# Automation Scheduling

本文档记录 v0.5 对本地定时任务和外部调度方式的评估. 当前阶段只提供可重复执行的 CLI 命令, 不在用户机器上创建真实系统计划任务, 不写入系统目录.

## 推荐方式

优先把 `paper-pilot daily` 作为唯一入口, 由用户选择调度器:

```powershell
paper-pilot daily --date 2026-07-02
```

在固定测试数据仍然是 `2026-07-02` 的阶段, 真实链路示例继续显式传入 `--date 2026-07-02`. 不建议把示例改成当天日期, 避免当天没有 arXiv 邮件时误判为功能失败.

重复调度时建议按意图选择幂等参数:

```powershell
paper-pilot daily --date 2026-07-02 --skip-existing-recommendation
paper-pilot daily --date 2026-07-02 --force-index
```

`--skip-existing-recommendation` 适合已经生成当天推荐, 只想补状态, 索引和报告的场景. `--force-recommend` 适合偏好更新后重跑推荐. `--force-index` 适合正文变更或索引文件需要重建的场景.

## Windows Task Scheduler

适合个人 Windows 桌面环境. 建议只保存命令模板, 由用户在系统界面中确认触发时间, 工作目录和账号权限.

示例动作:

```powershell
D:\CodeProgramming\CODE\pythoncode\paper_pilot\.venv\Scripts\python.exe -m paper_pilot.cli daily --date 2026-07-02
```

注意:

- 工作目录应指向项目根目录 `D:\CodeProgramming\CODE\pythoncode\paper_pilot`.
- API key 和邮箱授权码继续放在 `.env`, 不写进计划任务参数.
- 如果需要导入邮件, 可以使用 `--steps ingest,recommend,status,index,report --source imap`.
- 可把 `paper-pilot doctor --date 2026-07-02` 作为人工排障命令, 它只检查本地文件和环境变量存在性, 不联网, 不调用 LLM, 不下载 PDF.

## cron 或 systemd timer

适合 Linux 或 WSL 环境. 当前项目不自动生成 crontab 或 systemd unit, 只建议用户手动配置.

cron 命令模板:

```bash
cd /path/to/paper_pilot && .venv/bin/python -m paper_pilot.cli daily --date 2026-07-02
```

systemd timer 更适合长期后台运行, 但需要额外维护 unit 文件和日志路径, 对 v0.5 的本地 CLI 目标偏重.

## 外部调度器

GitHub Actions, NAS 定时任务或第三方自动化工具可以调度同一条 CLI 命令, 但需要额外处理本地数据目录, secrets 和网络权限. 当前阶段不推荐把个人邮箱授权码放到远程 CI.

## v0.5 结论

- 项目只实现 `paper-pilot daily`, 让每日流程可以被系统或外部调度器调用.
- 不自动创建 Windows Task Scheduler, cron 或 systemd timer.
- 不把日期默认改成当天日期. 如需默认日期, 通过 `automation.date_strategy` 和 `automation.default_date` 显式配置.
- 调度器只负责触发非交互准备步骤. 交互式阅读继续由用户运行 `paper-pilot review --date 2026-07-02`.

## v0.6 补充

- `daily` 支持推荐和索引的 skip / force 控制, 更适合被同一调度器重复触发.
- `doctor` 提供本地诊断入口, 用于确认配置, `.env`, 关键目录和 `2026-07-02` 数据文件是否完整.
- 调度器仍不负责交互式 `review`, 也不应把 secret 写入命令行参数或系统任务描述.

## v0.7 补充

- `daily` 和每日报告会提示半自动 review 命令:

```powershell
paper-pilot review --date 2026-07-02 --select high --yes
```

- 调度器仍只建议触发 `daily`. 半自动 review 会下载 PDF 并调用总结模型, 应由用户确认后显式运行.
- `doctor` 输出 `Status: OK`, `Status: WARN` 或 `Status: ERROR`, 可作为人工排障入口, 但仍不联网, 不调用 LLM, 不下载 PDF.

## v0.8 补充

- 每日报告会提示 `ask-date --select summarized` 和 `compare --select summarized` 建议命令.
- 调度器仍不自动运行 `ask-date` 或 `compare`. 这些命令会调用问答模型, 应由用户确认后显式运行.
