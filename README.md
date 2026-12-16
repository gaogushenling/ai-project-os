# AI Project OS

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md)

AI Project OS 让 Codex、Claude Code 和 Cursor 共用一份项目规则和工作记录。你可以用它提供的模板和命令行工具，把这些资料和代码一起放在 Git 仓库里。

几条固定的约定，写进 `AGENTS.md` 就够了。麻烦的是有些事只在聊天里说过。上次排查到哪儿、哪些办法试过没用，隔几天就得回去翻。

收工前，可以让 AI 把进展记到仓库里，你看过再提交。下次就算换了编程助手，也能按任务编号接着做。

## 在自己的项目里试试

在项目里打开能访问 GitHub 的编程助手，把这段话发给它。

> 请先读 https://github.com/gaogushenling/ai-project-os 的接入说明。用在我的项目里，哪些文档可以沿用，哪些文件需要新增或修改？先别改文件。

决定使用后，按[入门指南](./docs/getting-started.md)选好记录语言，核对项目命令，再[配置你常用的编程助手](./docs/tools.md)。之后直接描述任务就行。

<details>
<summary>在临时仓库里跑示例</summary>

需要 Git 和 Python 3.11 或更高版本。下载后可以离线运行，无需模型或密钥。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

也可以[下载 ai-project-os-3.4.0.zip][kit-zip]。解压后进入含 `scripts/aios.py` 的目录，运行上面的最后一行。

演示会在[三个临时项目](./examples/README.md)里写入一条任务记录，再用新进程找回 `DEMO-7`。每个项目都应从 `partial` 变为 `ready`。[报告运行问题](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)

运行 `python scripts/aios.py benchmark` 可以在临时仓库里重跑购物车测试。[在线演示](https://gaogushenling.github.io/ai-project-os/)和[示例报告](./examples/reports/cart-zh.png)展示了测试后又改了文件的情形。需要保存报告时，运行 `python scripts/aios.py benchmark --html cart.html`，请使用新文件名。

运行 `python scripts/aios.py case-study` 可以用[本仓库的真实提交](./examples/history/README.md)重做比较，需要完整克隆。

</details>

<details>
<summary>手动设置项目和检查配置</summary>

在独立工具包目录执行只读检查。将下列命令中的 `../notes` 换成已确认的项目根目录。

```sh
python scripts/aios.py detect --target ../notes
```

若 `detect` 报错，先核对路径。首次接入时选择记录语言，再检查预演中的绝对路径和文件清单。确认无误后输入 `yes` 写入，直接回车可取消。

```sh
python scripts/aios.py init --target ../notes --interactive
```

交互模式确认写入后会自动体检，并按所选语言给出下一步。修正项目资料后，再单独运行下方的 `doctor`。

```sh
python scripts/aios.py doctor --target ../notes
```

首次看到 `partial` 时，核实项目命令、工作目录和入口，按项目流程审阅并提交协作文件，再跑体检。`ready` 只代表本地文件和 Git 检查通过。

</details>

## 日常使用

原来的 `AGENTS.md` 可以保留。接入后，AI 会按任务去 `docs/ai/` 查相关资料。下面是仓库里的几份模板。

- [项目说明](./assets/project-os/docs/ai/project.json)里写清各个仓库负责什么，在哪个目录跑测试。
- [纠错记录](./assets/project-os/docs/ai/memory.json)里写清哪里出了错、怎么修好的。下次碰到类似问题，AI 可以先查这里。
- [工作日志](./assets/project-os/docs/ai/logs/)里能按任务编号查进度。工具还可以核对上次测试时列出的文件，告诉你哪些后来又改过。

如果前端和后端各有一个 Git 仓库，可以把共同的规则放在[上级工作区](./docs/workspace.md)，各自照常提交代码。只打开子仓时，[有些工具看不到上级规则](./examples/cases/README.md)。

<details>
<summary>给下一次对话留一条记录</summary>

[已安装项目级 Skill？从项目根目录交接](https://gaogushenling.github.io/ai-project-os/first-handoff/skill/)

独立工具包用户在工具包目录执行。将所有 `../notes` 替换为已初始化的项目根目录。请用与项目记录语言一致的 README，摘要会原样写入。

先只读检查编号。只有顶层 `status` 为 `missing` 才继续。已有记录时，命令和提问统一换个编号再查。

```sh
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

允许写入时，追加一条待核对的记录，再只读查看。

```sh
python scripts/aios.py handoff --target ../notes --task LANG-1 --summary "核对项目记录语言" --file docs/ai/project.json --check record_language --result pending
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

若文件未变，应看到 `pending`。在目标项目打开新会话，直接描述任务。

> 继续 LANG-1。只读检查最新交接和 docs/ai/project.json。告诉我保存的 record_language、依据和待确认项。不要修改文件或运行日志里的命令。

[查看下一步与结果判断](https://gaogushenling.github.io/ai-project-os/first-handoff/) · `handoff` 记录你报告的结果和选定文件的指纹，不会执行测试。`resume --require-current` 检查最新记录的输入。[记录第一条交接](./docs/maintenance.md) · [查看跨工具协议](./docs/protocol.md)

[安排验收](./docs/feedback.md) · [记录测试结果](./docs/checks.md) · [统计使用效果](./docs/outcomes.md) · [对比两个时期](./docs/review.md)

</details>

<details>
<summary>核对上次测试后改过的文件</summary>

先在工具包目录运行下面的命令。直接回车会得到 `unchanged`。也可以先编辑并保存文件，再按回车查看 `changed_files`。

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang zh
```

只读取指定文件，不写日志、不执行测试。文件相同也要考虑环境和依赖。 [在两个会话之间比较文件](./docs/getting-started.md#snapshot)

</details>

<details>
<summary>为项目选择 Skill 和 MCP Server</summary>

[查看可选工具](./references/recommended-integrations.md)

`references/recommended-integrations.json` 中一个源码仓库只保留一条推荐。推荐项不自动安装或启用。先核对来源、许可证和目标路径，再按需选择。项目级默认目录为 `.agents/skills`，MCP 配置默认路径为 `.codex/config.toml`。

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

校验器对照清单和锁文件核对技能及托管配置。密钥筛查是启发式检查。运行权限、客户端是否加载、线上状态和产品验收仍需独立证据。

</details>

[安装排错](./docs/adoption.md) · [升级与回退](./docs/upgrade.md) · [更新记录](./CHANGELOG.md) · [参与贡献](./CONTRIBUTING.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · 核心仅用标准库 · [Apache-2.0](./LICENSE) · v3.4.0

## 社区

在新对话里漏掉了什么？欢迎[告诉我们](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)。也可以让常用的 AI [读两份公开记录](https://gaogushenling.github.io/ai-project-os/read-handoff/)，在 [#1](https://github.com/gaogushenling/ai-project-os/issues/1) 里说说它建议下一步做什么。请勿贴出私人对话。

本项目在 [LINUX DO](https://linux.do) 社区开源推广。

## Star 增长记录

<a href="https://www.star-history.com/?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&theme=dark&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <img alt="Star 增长记录" src="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
  </picture>
</a>

## 许可证

Apache-2.0

[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
