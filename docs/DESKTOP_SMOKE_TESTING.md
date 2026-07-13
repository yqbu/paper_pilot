# Desktop Smoke Testing

本文档记录 Paper Pilot v1.1 Tauri 桌面原型的本地 smoke test. 桌面端仍是可选工作区, 不属于 v1.0 CLI 默认安装路径.

## 前置条件

- Windows 本机已安装 Node.js, npm, Rust 和 Cargo.
- Python CLI 已能在项目根目录运行.
- 优先使用固定测试日期 `2026-07-02`.
- PowerShell 如果拦截 `npm.ps1`, 使用 `npm.cmd`.

## 构建检查

```powershell
cd desktop
npm.cmd install
npm.cmd run build
cargo check --manifest-path src-tauri/Cargo.toml
```

预期结果:

- `vue-tsc` 和 Vite build 通过.
- Rust `cargo check` 通过.
- 依赖只写入 `desktop/node_modules` 和 `desktop/src-tauri/target`.
- 根项目 Python CLI 不新增桌面必需依赖.

## 手动运行

```powershell
cd desktop
npm.cmd run dev
```

手动检查:

- 点击项目目录输入框右侧的 `选择`, 能打开系统文件夹选择器.
- 选择 Paper Pilot 项目目录后, 顶部能显示 `项目目录可用`.
- 保持项目目录为空时, Tauri 能自动识别当前仓库.
- 默认进入亮色柔和的论文库三栏界面, 而不是命令中心.
- 切换日期到 `2026-07-02`.
- 左侧库导航显示最近推荐, 待读论文, 全部论文, 已总结, 已反馈, 缺少索引等视图.
- 中央论文列表显示推荐论文卡片, 包含 arXiv ID, 标题, 作者, 推荐等级, 推荐理由和本地状态标签.
- 搜索框能按标题或 arXiv ID 过滤当前论文集合.
- 推荐等级和阅读状态筛选能改变中央列表.
- 点击论文卡片后, 右侧详情面板展示概览, 问答, 对比和反馈标签页.
- 论文卡片的 `生成摘要`, `构建索引`, `提问`, `加入对比` 使用应用动作文案, 不把 CLI 命令作为主界面文案.
- 执行动作前弹出应用语义确认框, 结果在右侧抽屉中展示; 命令详情只在高级详情中显示.
- `导入论文` 打开高级工具, 因为当前导入需要来源和文件参数.
- `高级工具` 仍可覆盖全部公开 CLI, 但不作为默认入口.
- 设置与诊断页面运行 `doctor`, 输出 `Status: OK`, `Status: WARN` 或 `Status: ERROR`.
- UI 不显示 API key, 邮箱授权码或任何 secret 原文.

## 安全边界

- 桌面端默认不联网.
- 桌面端不引入远程数据库.
- 第一阶段不重写推荐, 总结, 问答, 对比或反馈核心逻辑.
- 可执行动作必须通过白名单 CLI 命令或等价的本地只读操作.
- 主界面使用应用动作文案, 命令预览只允许出现在高级详情或高级工具中.
- 桌面端不得执行缺少 `--yes` 的 `review` 命令.
- secret 继续由 `.env` 或系统环境变量管理, 桌面端只显示存在性或 doctor 输出.

## 回归检查

桌面 smoke test 完成后, 回到项目根目录运行:

```powershell
.venv\Scripts\python.exe -m pytest
```

预期结果: 全量 Python pytest 通过, 现有 CLI 行为不被桌面原型破坏.
