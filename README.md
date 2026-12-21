# AI Project OS

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**代码有 Git，AI 有 Project OS。**

AI Project OS 是面向 AI 编程的项目级记忆与协作框架。开发规范、设计决策和排错经验都保存在 Git 仓库里。换模型、换工具或开新会话，AI 都可以读取同一份项目记录。

[快速开始](#start) · [接入](#setup) · [协作](#workflow) · [验收](#testing) · [命令速查](#cli-reference) · [打开工作台示例][desk]

| 核心能力 | 能帮你做什么 |
| --- | --- |
| [项目记忆][notes] | 保存问题和解决办法，找出过期、重复或可能冲突的记录 |
| [任务交接][relay] | 按任务编号找回进度、试过的方案和下一步 |
| [经验复用][improve] | 从历史纠错中找出反复出现的问题，建议补充规则或测试 |
| [项目理解][profile] | 识别技术栈和本地依赖，列出可能用到的测试命令 |
| [上下文管理][notes] | 从长文档里找出相关段落，按 Token 预算分批读取 |
| [Skill 推荐][catalog] | 根据任务和项目依赖推荐技能，列出替代方案 |
| [MCP 管理][catalog] | 核对配置和锁定版本，找出功能重叠的工具 |
| [效果评估][outcomes] | 查看首次验收通过率、错误复发次数和交接判断准确率 |

可以沿用已有的 `AGENTS.md`。[查看 Codex、Claude Code 等工具的接入示例][tools]

<a id="start"></a>

## 快速开始

<details>
<summary>本地试用 · Git + Python 3.11+</summary>

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

需要 Git 和 Python 3.11 或更高版本。下载后可以离线运行，无需模型或密钥。

也可以[下载 ai-project-os-4.0.0.zip][kit-zip]。解压后进入含 `scripts/aios.py` 的目录，运行上面的最后一行。

演示会在[三个临时项目](./examples/README.md)里写入一条任务记录，再用新进程找回 `DEMO-7`。每个项目都应从 `partial` 变为 `ready`。[报告运行问题](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)

运行 `python scripts/aios.py benchmark` 可以在临时仓库里重跑购物车测试。[在线演示](https://gaogushenling.github.io/ai-project-os/)和[示例报告](./examples/reports/cart-zh.png)展示了测试后又改了文件的情形。需要保存报告时，运行 `python scripts/aios.py benchmark --html cart.html`，请使用新文件名。

运行 `python scripts/aios.py case-study` 可以用[本仓库的真实提交](./examples/history/README.md)重做比较，需要完整克隆。

</details>

用能访问 GitHub 的编程助手打开项目，发给它这段话。

> 请读 https://github.com/gaogushenling/ai-project-os 的接入说明，看看我的项目哪些文件可以沿用，哪些要新增或修改。只列清单，先别改文件。

[接入项目](./docs/getting-started.md)

助手需要能读取项目文件。换工具后，先确认它能找到项目规则和记录。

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

让项目经验像代码一样，可以积累、版本管理、共享和传承。

| 要查什么 | `docs/ai/` 下的文件 |
| --- | --- |
| 仓库分工、常用命令 | [project.json](./assets/project-os/docs/ai/project.json) |
| 出错原因、修复方法 | [memory.json](./assets/project-os/docs/ai/memory.json) |
| 任务进度、测试结果 | [logs/](./assets/project-os/docs/ai/logs/) |

例如，团队修过一个兼容性问题。订单列表为空时，旧版客户端只能处理 `[]`，收到 `null` 就会报错。把原因和修复办法记入 `memory.json`，审阅后随代码一起提交。

下次换一个助手改订单接口，可以这样问。

> 先读项目规则和订单接口的纠错记录。没有订单时应该返回什么？请说明原因，列出记录出处，先别改代码。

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

<a id="setup"></a>

## 接入与维护

| 操作 | 你可以做什么 |
| --- | --- |
| [首次接入](./docs/getting-started.md) | 先看会改哪些文件，再决定是否写入 |
| [记录语言](./docs/getting-started.md) | 为日志、记忆和交接选择中文、英语、日语或俄语 |
| [接入体检](./docs/adoption.md) | 检查入口、配置和 Git 提交，列出缺项 |
| [更换助手](./docs/tools.md) | 让 Codex、Claude Code、Cursor 和 GitHub Copilot 读取同一套约定 |
| [多个仓库](./docs/workspace.md) | 查清文件属于哪个仓库、测试该在哪个目录跑 |
| [工具安装](./references/recommended-integrations.md) | 只安装选中的技能或配置，记录来源与锁定版本 |
| [跨平台校验](./docs/workspace.md) | 核对 Skill 内容，处理 Windows 和 Linux 的换行差异 |
| [记录管理](./docs/maintenance.md) | 按编号归档或恢复旧记录，保留原始依据 |
| [升级与回退](./docs/upgrade.md) | 预览模板差异，保留项目记录，必要时从备份恢复 |

多仓项目从[上级工作区](./docs/workspace.md)打开。只打开子仓时，[有些助手读不到上级规则](./examples/cases/README.md)。

<a id="workflow"></a>

## 任务协作

| 项目约定 | AI 接到任务后该怎么做 |
| --- | --- |
| [明确目标](./SKILL.md) | 根据你要的结果确定改动范围、失败情形和验收办法 |
| [任务分工](./docs/feedback.md) | 小改动由一个助手完成，大任务拆开并行做，最后统一复核 |
| [业务知识](./docs/practice.md) | 把术语、规则和出处整理成项目 Wiki，标出缺失或互相矛盾的定义 |
| [协作进度](./docs/protocol.md#board) | 分开看每项工作的负责人、验收条件和阻塞，换会话也能接着做 |
| [本地工作台](./docs/team.md#dashboard) | 打开一个离线页面，查看谁在处理任务、卡在哪里、下一步做什么。 |
| [规则对照与回退](./docs/team.md#trial) | 追踪一条新规则能否减少返工，发现首轮通过率下降或成本上升时提示复核。 |
| [工作流与返工](./docs/team.md#flow) | 从需求、修复、重构或评审模板开始，按依赖关系安排工作，保留无关任务的成果。 |
| [并行开发与评审](./docs/team.md#worktrees) | 查看多个工作树改了哪些相同文件，把退回意见交给具体负责人。 |
| [反复失败](./docs/practice.md) | 对照前几次失败，区分已知原因和待查线索，避免照原样重试 |
| [可选接入](./docs/practice.md) | 用已有 CodeGraph 索引找调用关系，或在会话开始和结束时提示未完成的任务 |
| [按需读文档](./docs/maintenance.md) | 按开发、审查、验证或运维任务查资料，保留必读规则 |
| [处理冲突](./SKILL.md) | 核对文档、代码和纠错记录的更新时间，保留仍有效的约束 |
| [权限确认](./docs/getting-started.md) | 对发布、数据库变更等操作重新确认权限，旧日志不能代替授权 |
| [交付说明](./SKILL.md) | 分别说明改了什么、测试了什么、用户实际能否使用 |

<a id="testing"></a>

## 开发与验收

| 操作 | 你可以做什么 |
| --- | --- |
| [文件比对](./docs/getting-started.md#snapshot) | 不用初始化就能对比选定文件，未提交的修改也能查到 |
| [验收计划](./docs/feedback.md) | 根据代码改动列出要测的功能、接口和边界情况 |
| [执行前检查](./docs/checks.md) | 提前发现超时设置、运行环境等条件不符合要求 |
| [测试留档](./docs/checks.md) | 记录指定命令的结果，重试通过也保留第一次失败 |
| [交接复验](./docs/feedback.md) | 核对上次登记的文件和依赖，确认哪些检查需要重跑 |
| [跨仓验收](./docs/review.md) | 汇总各仓库的首次结果，避免把返修通过算成一次通过 |
| [对照实验](./examples/README.md) | 用两组实测记录比较耗时、Token 用量和人工纠正次数 |
| [历史回放](./examples/history/README.md) | 用公开提交重现代码变化，检查是否需要重新测试 |
| [离线报告](./docs/maintenance.md) | 在本地生成体检、验收和效果对比的 HTML 报告 |

<a id="cli-reference"></a>

<details>
<summary>命令速查 · 按用途分组</summary>

在工具包目录运行 `python scripts/aios.py --help`。查看某条命令的参数，例如 `python scripts/aios.py memory --help`。

| 用途 | 子命令 |
| --- | --- |
| 了解项目 | `detect` `profile` `workspace` |
| 接入与适配 | `init` `bridge` |
| 检查与升级 | `doctor` `validate` `upgrade` |
| 定位资料 | `context` `focus` |
| 整理记忆 | `memory` |
| 交接任务 | `handoff` `resume` `relay` `board` |
| 本地工作台 | `dashboard` `events` |
| 规则对照与回退 | `trial` |
| 工作流与返工 | `flow` |
| 并行开发与评审 | `worktrees` |
| 知识与复盘 | `knowledge` `learn` |
| 可选工具 | `graph` `hook` |
| 选择和安装工具 | `catalog` `recommend` `install` |
| 跨平台校验 | `portable-locks` |
| 比对与验收 | `snapshot` `plan` `preflight` `feedback` |
| 记录实际结果 | `capture` `observe` |
| 跨仓与交接复核 | `first-attempts` `recovery-check` |
| 效果统计 | `metrics` `insights` |
| 离线示例 | `demo` `benchmark` `case-study` |
| 工具包自检 | `check` |

</details>

<details>
<summary>还需要人工确认的事</summary>

| 范围 | 目前的限制 |
| --- | --- |
| 项目识别 | 本地扫描只到两层子目录，推测的命令仍要试跑 |
| 记忆和规则 | 合并记录、把纠正意见写成规则，都由你决定 |
| Skill 和 MCP | 只核对本地资料。上游最新版本和服务在线状态需另查 |
| 交接和效果 | 只比对登记的文件。节省了多少时间和 Token，要用自己的实测记录计算 |

</details>

[安装排错](./docs/adoption.md) · [升级与回退](./docs/upgrade.md) · [更新记录](./CHANGELOG.md) · [参与贡献](./CONTRIBUTING.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · 核心仅用标准库 · [Apache-2.0](./LICENSE) · v4.0.0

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

[desk]: https://gaogushenling.github.io/ai-project-os/workbench/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
[profile]: ./docs/adoption.md
[notes]: ./docs/maintenance.md
[relay]: ./docs/protocol.md
[catalog]: ./references/recommended-integrations.md
[improve]: ./docs/workspace.md
[outcomes]: ./docs/outcomes.md
[tools]: ./docs/tools.md
