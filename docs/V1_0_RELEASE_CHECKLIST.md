# v1.0 Release Checklist

本文档记录 v1.0 稳定版收尾验证结果. 固定真实链路日期为 `2026-07-02`.

## Verification Summary

验证日期: 2026-07-05.

结果:

- 全量 pytest 通过.
- `doctor` 从初始 `Status: ERROR` 修复到 `Status: WARN`.
- `daily --skip-existing-recommendation` 可复用已有推荐, 准备 reading state, 本地索引和 report.
- `review --select high --yes` 可执行半自动高优先级论文总结.
- `ask-date --select summarized` 可基于本地正文和索引回答, 并输出 `Sources:`.
- `compare --select summarized` 可输出结构化 Markdown 对比, 并输出 `Sources:`.
- `feedback-status --limit 10` 可读取本地偏好和反馈日志.

## Commands Run

```powershell
.venv\Scripts\python.exe -m pytest
```

结果: `90 passed`.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli doctor --date 2026-07-02
```

初始结果: `Status: ERROR`. 缺少 `reading_state`, `search_index` 和 `reports`.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli daily --date 2026-07-02 --skip-existing-recommendation
```

结果:

- 推荐已存在, 跳过重新生成.
- `data/reading_state/2026-07-02.json` 已准备.
- `data/search_index/2607.00597.json` 已生成.
- `data/reports/2026-07-02.md` 已生成.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli review --date 2026-07-02 --select high --yes
```

结果:

- 总结成功: `2607.01224`, `2607.00692`, `2607.00269`.
- 已存在并跳过: `2607.00597`.
- 未自动写入主观反馈.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli index 2607.01224 2607.00692 2607.00269
```

结果:

- `data/search_index/2607.01224.json` 已生成.
- `data/search_index/2607.00692.json` 已生成.
- `data/search_index/2607.00269.json` 已生成.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli daily --date 2026-07-02 --steps report
```

结果: `data/reports/2026-07-02.md` 已刷新.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"
```

结果: 命令成功, 输出包含本地 `Sources:`.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli compare --date 2026-07-02 --select summarized
```

结果: 命令成功, 输出包含 `## 方法`, `## 证据`, `## 数据集`, `## 局限`, `## 可复现性`, `## 适合后续阅读的理由` 和本地 `Sources:`.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli feedback-status --limit 10
```

结果: 命令成功, 可读取 `memory/preference.md` 和最近反馈.

```powershell
.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli doctor --date 2026-07-02
```

最终结果: `Status: WARN`.

WARN 原因:

- 2026-07-02 已导入 913 篇论文.
- 当前已有 4 篇正文, 4 篇总结, 4 个索引.
- 大多数导入论文尚未总结, 属于可修复缺口, 不阻塞 v1.0 CLI 稳定版.

## v1.0 Release Criteria

- [x] 本地数据格式已冻结在 `docs/DATA_FORMATS.md`.
- [x] README 已包含完整每日使用流程.
- [x] `docs/TESTING.md` 已包含 v1.0 smoke test 清单.
- [x] `docs/CHANGELOG.md` 和 `docs/ROADMAP.md` 已更新.
- [x] 全量 pytest 通过.
- [x] 真实链路 CLI smoke test 通过核心闭环.
- [x] 未引入桌面重依赖.
- [x] 未引入远程数据库.
- [x] 未默认联网检索.
- [x] `doctor` 不显示 secret 原文.

## Known Non-blocking Gaps

- `doctor` 最终为 `WARN`, 因为 2026-07-02 的 913 篇导入论文中只有 4 篇已有正文, 总结和索引.
- `daily --date 2026-07-02` 对全量 913 篇执行 index 步骤时会输出大量“未找到本地正文”跳过消息. 这不影响结果, 但后续可以优化为只对推荐集或已总结集建索引.
- PowerShell 直接调用 `paper-pilot.exe` 时中文可能受控制台编码影响, 使用 `.venv\Scripts\python.exe -X utf8 -m paper_pilot.cli ...` 可以得到稳定 UTF-8 输出.
