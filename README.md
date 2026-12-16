# AI Project OS

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**上个会话说测试通过了。你改了代码，还没提交。下个会话知道该重测吗？**

AI Project OS 把项目规则、验证命令和交接记录保存在 Git 仓库里。换人接手，或从 Codex 切到 Claude Code、Cursor，都能核对上次验证过的文件，知道哪些结论需要重新确认。

[在线切换 6 种改动](https://gaogushenling.github.io/ai-project-os/) · [让你的 AI 试读交接](https://gaogushenling.github.io/ai-project-os/read-handoff/) · [Codex 和 Copilot 在子仓里能读到什么？](./examples/cases/README.md)

## 先试一次离线交接

一件商品 6 元，买 3 件。上次测试通过后，有人把乘法改成了加法。Git 提交号没变，购物车总价却从 18 元变成了 9 元。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py benchmark
```

需要 Git 和 Python 3.11+。示例在临时仓库离线运行，无需模型或密钥。

[下载 ai-project-os-3.4.0.zip][kit-zip]。解压后进入含 `scripts/aios.py` 的目录，运行 `python scripts/aios.py benchmark`。

| 改了什么 | 实际重跑 | 核对上次登记的文件 |
| --- | --- | --- |
| 只改说明文档 | 通过 | 文件未变 |
| 改了计算逻辑，尚未提交 | 失败 | `cart.py` 已变，需重测 |
| 恢复计算逻辑，只把期望值改成 19 | 失败 | `test_cart.py` 已变，需重测 |

**6 种固定状态里，只看历史会误用 3 次通过记录，核对文件后误用 0 次。** 示例每次都重跑测试。实际交接只比对登记过的文件，漏记的依赖或环境变化仍可能让测试失败。

想看单仓、多仓和已有规则的项目如何交接？运行 `python scripts/aios.py demo`。三个示例都应显示 `partial → ready`，并由新进程找回 `DEMO-7`。[查看三个示例](./examples/README.md) [没跑通？反馈卡点](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)

[看故障时的报告](./examples/reports/cart-zh.png) · [用本仓库的 4 次提交复现一次误报](./examples/history/README.md)

[![25 秒回放 · 购物车测试与文件变化](./docs/site/cart.gif)](https://gaogushenling.github.io/ai-project-os/#home)

<details>
<summary>用自己的文件试一次，无需初始化</summary>

先在工具包目录运行这条命令，直接回车会看到 unchanged。要换成自己的文件，把 . 改为项目根目录，把 README.md 改为相对路径。在编辑器里保存一次修改后按回车，查看 changed_files。

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang zh
```

只读取指定文件，不写日志、不执行测试。文件相同也要考虑环境和依赖。 [在两个会话之间比较文件](./docs/getting-started.md#snapshot)

</details>

## 接入自己的项目

**已有 AGENTS.md 也可以用。** 原来的规则说明项目该怎么做，交接记录说明某次任务具体查过什么。把工具包和目标项目一起交给 AI，复制下面这段话。

> 帮我接入 AI Project OS。先只读检查项目规则和 Git 边界。如果我和项目都没指定记录语言，请先问我“项目日志、记忆和交接用哪种语言？中文（默认）、英语、日语还是俄语？”等我回答后再写入。展示预演，保留原有规则，只执行已授权的操作。最后用体检和一次真实任务验证。

[打开接入指南](./docs/getting-started.md) · [已安装项目级 Skill？](./docs/getting-started.md#project-skill) · [查看各客户端如何读取同一份记录](./docs/tools.md)

<details>
<summary>手动接入，先看会改哪些文件</summary>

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

## 已有项目规则、记忆和技能，如何分工？

| 已有能力 | 解决的问题 | 购物车示例 |
| --- | --- | --- |
| AGENTS.md | 项目有哪些规则？ | 告诉接手者交付前要跑哪个测试。 |
| 会话记忆 | 之前为什么这样做？ | 保留上次讨论的上下文，跨工具可见性取决于客户端。 |
| Skill | 这类任务怎么做？ | 复用排查总价错误的步骤。 |
| AI Project OS | 上次通过的记录涉及哪些文件？ | 核对 `cart.py` 和 `test_cart.py`，指出需要复验的改动。 |

## 第一次交接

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

## 再试两个实际问题

- **换一个提交就要全部重测吗？** 运行 `python scripts/aios.py case-study` 回放本仓库的历史。9 次判断中，按提交号会额外复验 6 次，按文件会多验 1 次。两个结论共用一个文件时，只改其中一项也会触发两项复验。 需要完整 Git 克隆。
- **希望保留一份可分享的报告？** 运行 `python scripts/aios.py benchmark --html cart.html`，用浏览器打开新生成的中文报告。文件名已存在时请换个名字。

[排查接入问题](./docs/adoption.md) · [管理多仓](./docs/workspace.md) · [升级与回退](./docs/upgrade.md) · [选择 Skill 和 MCP Server](./references/recommended-integrations.md)

[规划验收](./docs/feedback.md) · [记录检查结果](./docs/checks.md) · [衡量实际效果](./docs/outcomes.md) · [复盘](./docs/review.md) · [更新说明](./CHANGELOG.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · 核心仅用标准库 · [Apache-2.0](./LICENSE) · v3.4.0

## 初衷与目标

个人 AI 开发工作台千人千面。AI Project OS 提供轻量的项目级底座，以项目级协作层的形式存在。不同的 AI 工具、IDE 和开发环境共享同一份最小共同基础，用它来查阅项目事实、管理已引入的能力及其风险边界、保留必要的纠偏和交接证据。

同一产品的多个仓库可共用一个父层，各自保留原生规则和 Git 历史。默认初始化只生成 8 个核心文件并补充忽略规则。项目数据、路由和日志在 `--force` 下也会保留。定制过的协议入口请先用 `upgrade` 预演。

<details>
<summary>可选能力与验证边界</summary>

`references/recommended-integrations.json` 中一个源码仓库只保留一条推荐。推荐项不自动安装或启用。先核对来源、许可证和目标路径，再按需选择。项目级默认目录为 `.agents/skills`，MCP 配置默认路径为 `.codex/config.toml`。

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

校验器对照清单和锁文件核对技能及托管配置。密钥筛查是启发式检查。运行权限、客户端是否加载、线上状态和产品验收仍需独立证据。

</details>

用 Claude Code 或 Cursor 试读了 A、B 两份样本？欢迎在 [#1](https://github.com/gaogushenling/ai-project-os/issues/1) 简述 AI 各自建议怎么做。评论公开，请勿粘贴原始对话。

试过一次真实交接？欢迎在[反馈区](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)告诉我们，你用了什么工具、新会话遗漏了什么。示例请去掉私有信息。

[贡献与反馈](./CONTRIBUTING.md)

## 社区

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
