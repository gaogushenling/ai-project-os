# 更新说明

**中文** | [English](./CHANGELOG_en.md) | [日本語](./CHANGELOG_ja.md) | [Русский](./CHANGELOG_ru.md)

## 0.2.0

在新检出的仓库里使用 Git 与 Python 3.11+ 运行 `python scripts/aios.py demo`。无需安装依赖，原脚本入口继续有效。

- [探测与体检](./docs/adoption.md)核对项目证据、指令入口、仓库归属及提交状态。先运行 `detect` 与 `doctor`。
- [各客户端共享同一份协作层](./docs/tools.md)。按需添加 Codex、Claude Code、Cursor 和 GitHub Copilot 的入口，保留原有指令。
- [按任务检查上下文与记忆](./docs/maintenance.md)。审阅过期、重复和潜在冲突项，按编号预演归档与恢复。
- 交接保留验收条件与证据。小任务由一名执行者完成，大任务保留必要的独立复核与一名集成负责人。
- [从 be6078b 预演升级](./docs/upgrade.md)。审核两份协议的差异，并保留本地恢复编号。项目数据和定制路由继续保留。

### 兼容范围

数据结构保持第 1 版。协议来源不明时需人工比较。客户端实际加载行为需要单独验收。[离线示例](./examples/README.md)检查本地接入效果，无法评估模型表现。
