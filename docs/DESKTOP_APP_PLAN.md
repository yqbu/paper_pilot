# Desktop App Plan

本文档记录 Paper Pilot 桌面应用 v1.1 / v2.0-preview 路线. 当前优先级仍是 v1.0 CLI 稳定版. 桌面端技术路线收敛为 Rust + Tauri + Vue 3 + Element Plus. 桌面端第一阶段定位为论文库中心应用: 覆盖 CLI 的公开能力, 但主界面围绕论文, 论文集合和阅读动作组织, 不把 CLI 命令作为主要操作模型.

## 目标

- 提供本地优先的论文阅读工作台.
- 复用现有 `paper-pilot` CLI, `config.yaml`, `data/` 和 `memory/`.
- 降低每日阅读流程中的切换成本, 让推荐, summary, ask, ask-date, compare 和 feedback 更容易串联.
- 覆盖 `init`, `ingest`, `mailboxes`, `list`, `recommend`, `status`, `daily`, `doctor`, `summarize`, `index`, `review`, `ask`, `ask-date`, `compare`, `feedback` 和 `feedback-status`.
- 保持 CLI 作为自动化, smoke test 和脚本入口.

## 非目标

- 不重写推荐, 总结, 问答, 对比或反馈核心逻辑.
- 不引入远程数据库.
- 不默认联网检索.
- 不默认下载 PDF 或调用 LLM.
- 不默认上传论文正文, 偏好文档或反馈日志.
- 不在界面中显示 API key, 邮箱授权码或 secret 原文.
- 不让桌面端依赖成为 CLI 的必需依赖.

## 第一阶段架构

桌面端第一阶段只复用本地 CLI 和本地文件. 推荐结构:

```text
desktop/
  src-tauri/
    src/
      commands/
      services/
      main.rs
    tauri.conf.json
  src/
    app/
    components/
    composables/
    pages/
    types/
    main.ts
  package.json
```

职责边界:

- 读取 `config.yaml` 获取 `storage.data_dir` 和 `storage.memory_dir`.
- 读取 `data/papers/by_date/YYYY-MM-DD.json`, `data/recommendations/YYYY-MM-DD.json`, `data/reading_state/YYYY-MM-DD.json`, `data/reports/YYYY-MM-DD.md`, `data/summaries/*.md`, `memory/preference.md` 和 `memory/feedback_log.md`.
- Rust / Tauri 层负责项目目录选择, 本地文件读取, JSON 解析, CLI 子进程调用, 日志收集和错误归一化.
- Vue 层负责页面状态, 筛选, 排序, 论文卡片, 详情面板, 应用动作确认和用户输入.
- 执行动作时使用应用动作模型, 例如“生成摘要”, “构建索引”, “向选中论文提问”, “对比论文”, 底层可继续调用等价 CLI 命令.
- 所有业务规则继续由现有 Python 模块和 CLI 保持单一来源.
- 桌面端只负责展示状态, 组织命令, 收集用户输入和展示短错误.

Tauri command 边界:

- `select_project_dir`: 选择并记住项目目录.
- `load_project_config`: 读取非 secret 配置和数据目录.
- `load_day_snapshot`: 按日期聚合 papers, recommendations, reading state, report 和 summary 文件存在性.
- `run_doctor`: 调用 `paper-pilot doctor --date YYYY-MM-DD`.
- `run_cli_command`: 只允许白名单命令, 覆盖当前公开 CLI. 对 `review` 强制要求 `--yes`, 避免桌面端启动交互式命令后卡住.
- `feedback-status`: 第一阶段通过 `run_cli_command` 调用 CLI, 暂不新增单独业务 command.

## 论文库中心设计

桌面端主界面采用混合论文库模型: 默认进入最近日期或当前日期的论文集合, 搜索和筛选可以逐步扩展到全库. 用户看到的是论文, 状态和应用动作, 不是 `paper-pilot xxx` 命令.

主界面结构:

| 区域 | 内容 | 覆盖能力 |
|---|---|---|
| 顶部栏 | 项目目录, 日期, 搜索, 刷新, 本地状态 | 项目选择, 日期切换, 本地状态刷新 |
| 左侧导航 | 最近推荐, 待读论文, 全部论文, 已总结, 已反馈, 缺少索引 | reading state 和本地产物视图 |
| 中央论文列表 | 论文卡片, 推荐理由, 偏好依据, 状态标签, 快捷动作 | list, recommend, summarize, index |
| 右侧详情 | 概览, 问答, 对比, 反馈 | ask, ask-date, compare, feedback |
| 设置与诊断 | doctor, 高级工具, 命令详情 | doctor 和 CLI 兜底入口 |

所有动作遵循同一执行模型:

1. Vue 组件以应用动作命名, 例如“生成摘要”, “构建索引”, “向选中论文提问”.
2. UI 先展示应用语义确认, 用户确认后才执行.
3. Tauri 通过白名单和参数校验调用 Python CLI 子进程, 不使用 shell 拼接命令.
4. stdout 和 stderr 进入结果抽屉, 命令详情默认折叠在高级详情中.
5. 命令完成后刷新本地日期快照.
6. 默认不启用 `--web`, 不显示 secret, 不接入远程数据库.

前端技术约定:

- 使用 Vue 3 + TypeScript + Composition API + `<script setup lang="ts">`.
- 使用 Element Plus 作为 Element UI 在 Vue 3 生态下的组件库.
- 使用 Vite 作为前端构建入口.
- 页面组件保持薄层, 数据读取, 筛选, CLI 调用和错误状态放入 `composables/`.
- 不在前端复制推荐, 总结, 问答, 对比或反馈业务规则.
- 大表格优先使用 Element Plus table, 后续如当天论文规模明显增大再评估虚拟列表.

## 安全与隐私边界

- 设置页只能显示 secret 是否存在, 不显示 `PAPER_PILOT_API_KEY` 或 `PAPER_PILOT_EMAIL_PASSWORD` 原文.
- 默认不联网. 只有用户显式触发与 CLI 等价的命令时, 才可能调用 LLM, 下载 PDF 或启用 `--web`.
- 不引入远程数据库, 不上传本地 PDF, 正文, 偏好或反馈日志.
- 桌面日志不得记录 secret 原文.
- 错误提示复用 CLI 短消息风格, 默认不展示 traceback.

## MVP 页面

v1.1 MVP 默认主界面是论文库三栏工作台. 下列页面说明作为功能分解和高级入口规划保留, 不再表示默认主导航. 命令中心只作为设置与诊断中的高级工具, 不作为主体验.

### 项目准备

用途: 将项目初始化和论文导入从命令行迁移到 GUI 表单.

操作:

- 运行 `paper-pilot init --config ... --data-dir ... --memory-dir ...`.
- 运行 `paper-pilot ingest --source manual|imap --date YYYY-MM-DD`.
- manual 来源要求用户填写邮件文本文件路径.
- 运行 `paper-pilot mailboxes` 校验 IMAP 文件夹.
- 运行 `paper-pilot list --date YYYY-MM-DD` 查看当天论文.

### 每日流程

用途: 将每日准备链路拆成可点选步骤.

操作:

- 选择 `daily` 步骤: ingest, recommend, status, index, report.
- 控制 `--skip-existing-recommendation`, `--force-recommend` 和 `--force-index`.
- 运行 `recommend`, `status` 和 `index --date`.
- 运行 `review --date YYYY-MM-DD --select ... --yes`.
- 对勾选或手动输入的 arXiv ID 运行 `summarize`.

### Dashboard

用途: 快速判断今天是否可读, 下一步该做什么.

显示内容:

- 当前项目目录和日期.
- 论文总数.
- high / medium / low / unknown 推荐统计.
- selected, summarized, indexed, feedback, skipped 状态数量.
- 最近 doctor 状态: OK / WARN / ERROR.
- `data/reports/YYYY-MM-DD.md` 中的下一步命令.

操作:

- 切换日期.
- 运行或复制 `paper-pilot doctor --date YYYY-MM-DD`.
- 运行或复制 `paper-pilot daily --date YYYY-MM-DD`.
- 运行或复制 `paper-pilot review --date YYYY-MM-DD --select high --yes`.

### 每日论文列表

用途: 浏览当天推荐, 快速筛选和选择论文.

显示内容:

- arXiv ID, 标题, 推荐等级, 状态标签和简短推荐理由.
- 状态标签: recommended, selected, summarized, indexed, feedback, skipped.
- 缺少正文, 缺少索引, 已总结但未反馈等可修复状态.

操作:

- 按 high, medium, low, unknown 筛选.
- 按 selected, summarized, indexed, feedback, skipped 筛选.
- 选择论文并生成 `review --select` 命令.
- 打开论文在阅读工作台中的详情.

### 阅读工作台

用途: 围绕一篇或多篇论文完成阅读, 问答, 对比和反馈.

布局:

- 左侧: 当天论文列表和筛选.
- 中间: summary, 推荐理由, 本地正文片段或报告摘录.
- 右侧: ask, ask-date, compare, feedback 操作区.

操作:

- 已有 summary 时默认只读展示, 不重写.
- 缺少本地正文时提示运行 `summarize`, 不自动下载 PDF.
- 对已总结论文生成 `ask` 或 `ask-date --select summarized`.
- 多选论文生成 `compare`.
- 输入反馈并先支持 `feedback --dry-run` 预览.

### 偏好与反馈

用途: 看见偏好和反馈如何影响后续推荐.

显示内容:

- `memory/preference.md` 摘要.
- 最近 `memory/feedback_log.md` 记录.
- `feedback-status --limit N` 等价结果.

操作:

- 对选中论文执行 feedback dry-run.
- 正式写入 feedback 时复用 CLI 行为.
- 缺少 API key 时只写本地反馈日志, 并显示偏好文档未更新.

### 设置与 Doctor

用途: 管理本地项目路径, 检查配置和数据完整性.

显示内容:

- 当前项目目录.
- 非 secret 配置摘要.
- `PAPER_PILOT_API_KEY` 和 `PAPER_PILOT_EMAIL_PASSWORD` 是否存在.
- `doctor --date YYYY-MM-DD` 等价诊断结果.
- `config.example.yaml` 作为配置参考.

操作:

- 选择项目目录.
- 打开 `config.yaml` 和 `config.example.yaml`.
- 运行或复制 doctor 命令.
- 只编辑非 secret 配置的能力留到 v2.0-preview.

### 命令中心

用途: 为 CLI 全量功能提供兜底入口, 避免用户为了少数命令回到终端.

操作:

- 按分组显示初始化与导入, 数据与每日, 阅读处理, 问答对比, 反馈诊断.
- 每个动作都显示命令预览, 支持复制和确认执行.
- 对缺少必填输入的动作显示禁用原因.
- `review` 始终生成非交互式 `--select ... --yes` 形式.
- `feedback` 默认 dry-run, 用户明确关闭后才正式写入.

## 技术路线评估

### Tauri + Vue + Element Plus

优点:

- Rust 后端性能和资源占用更适合作为长期桌面壳.
- Vue + Element Plus 更适合做表格, 表单, 分栏阅读, 弹窗, 标签和设置页.
- UI 质感和交互开发效率优于 PySide6 路线.
- Tauri command 边界适合把本地文件和 CLI 调用封装成受控 API.
- 后续可以用前端 E2E 工具覆盖桌面主要流程.

风险:

- 引入 Rust / Node / 前端工程链, 项目复杂度更高.
- 需要明确前端与 Python CLI 的边界, 避免业务逻辑在前端复制.
- 需要维护 Python CLI, Rust 命令层和 Vue UI 三层契约.
- 打包流水线需要处理 Python 环境, `paper-pilot` 命令发现和项目目录权限.

适用阶段:

- 作为 v1.1 原型和 v2.0-preview 的主路线.

### PySide6

保留为历史评估路线, 不作为当前推荐实现:

- 优点是 Python 内集成直接, 原型门槛低.
- 已知问题是 UI 质感和复杂交互打磨成本高, 性能体验不如 Rust + WebView 路线.
- 后续除非 Tauri 路线遇到不可接受的本地集成阻塞, 不再优先投入 PySide6.

### 当前决策

- v1.1: 使用 Tauri + Vue 3 + TypeScript + Element Plus 做桌面原型.
- v2.0-preview: 沿用同一技术栈进入打包验证和 E2E smoke test.
- 桌面依赖保持可选, 不能进入 CLI 默认安装路径.

## 分阶段路线

### v1.0, CLI 稳定版

目标: 完成本地 CLI 稳定化, 不实现桌面端.

交付:

- 冻结本地数据格式说明.
- 统一 CLI 常见错误输出.
- README 增加完整每日使用流程.
- `docs/TESTING.md` 增加 v1.0 smoke test.
- 更新 CHANGELOG 和 ROADMAP.
- 全量 pytest 通过.

### v1.1, 桌面原型

目标: 验证桌面工作台形态, 不改变核心业务逻辑.

阶段:

1. Tauri 骨架: 建立 `desktop/` 可选工作区, 接入 Vue 3, TypeScript, Vite 和 Element Plus.
2. 只读数据层: Rust command 读取项目目录, `config.yaml`, 推荐 JSON, reading state, report, summary 存在性和 feedback 摘要.
3. Dashboard 和列表: Vue 页面实现统计卡片, 状态标签, 推荐等级筛选和下一步命令展示.
4. Doctor 集成: 通过 Tauri command 调用 `paper-pilot doctor --date YYYY-MM-DD`, 只显示 secret 存在性.
5. 命令桥接: 支持复制或显式运行 `daily`, `review --select high --yes`, `ask-date`, `compare`, `feedback --dry-run`.
6. 原型验收: 桌面 smoke test 通过, 且 `.venv\Scripts\python.exe -m pytest` 仍通过.

### v2.0-preview, 桌面化发布准备

目标: 基于 Tauri + Vue + Element Plus 形成可打包预览版.

阶段:

1. 打包验证: 完成 Windows 首包验证, 记录体积, 启动速度, CLI 调用路径和日志位置.
2. Python CLI 发现策略: 明确使用当前 venv, 用户配置路径或内置启动脚本, 避免桌面端暗中复制业务逻辑.
3. E2E smoke test: 覆盖打开项目目录, 切换日期, 查看推荐, 运行半自动 review, 查看 summary, 发起 ask-date / compare, dry-run feedback 和查看 feedback-status.
4. 配置编辑: 只允许编辑非 secret 配置. secret 继续通过 `.env` 或系统环境变量管理.
5. 发布门槛: 保留 CLI 全功能兼容, 不破坏自动化, 定时任务和真实链路测试.

## 验收清单

v1.1 原型验收:

- 能打开项目目录.
- 能读取 `config.yaml`, `data/` 和 `memory/`.
- 能显示 `2026-07-02` 的推荐, reading state, summary 和 report.
- 能展示 `feedback-status` 等价信息.
- 能展示 doctor 状态, 且不显示 secret 原文.
- 能复制或显式运行 `paper-pilot review --date 2026-07-02 --select high --yes`.
- 能复制或显式运行 `paper-pilot ask-date --date 2026-07-02 --select summarized "这些论文共同使用了哪些证据?"`.
- 能复制或显式运行 `paper-pilot compare --date 2026-07-02 --select summarized`.
- 不默认联网.
- 不引入远程数据库.
- 不破坏现有 CLI 全量 pytest.

v2.0-preview 进入门槛:

- v1.0 CLI 已稳定通过全量 pytest.
- v1.1 Tauri 原型已验证页面结构, 本地文件读取, doctor 集成和 CLI 命令桥接.
- Vue 页面组件边界清晰, route/page 组件保持薄层, 复杂状态进入 composables.
- Rust command 白名单和 secret 不显示规则已覆盖 smoke test.
- 桌面依赖仍为可选安装, 不影响 CLI 默认使用.
