# AI Project OS

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**换个会话，继续上次的工作。** 把项目规则、验证命令和交接证据留在仓库里。下一位开发者或 AI 可以追到原始记录，知道该从哪里开始、还差什么。

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · 核心仅用标准库 · [Apache-2.0](./LICENSE)

[接入指南](./docs/getting-started.md) · [三个示例](./examples/README.md) · [多工具适配](./docs/tools.md) · [更新说明](./CHANGELOG.md) · [跨工具协议 v1](./docs/protocol.md) · [真实项目案例](./examples/history/README.md)

[按需定位长文档、核对文件归属、迁移旧锁](./docs/workspace.md) · [用真实任务衡量效果](./docs/outcomes.md) · [用两期证据复盘](./docs/review.md) · v3.1.0

## 先试一次离线交接

只需 Git 和 Python。演示在临时目录运行，无需模型或 API 密钥。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

| 演示场景 | 需要解决的问题 | 如何判断通过 |
| --- | --- | --- |
| 单仓库 | 规则生成了，下一次克隆能拿到吗？ | 体检能从 Git 提交中找到共享文件 |
| 多仓库 | 前端、后端共用规则，会把代码一起提交吗？ | 父仓索引里没有子仓源码或 Git 链接 |
| 已有规范 | 接入后原有规则还能保留吗？ | 发现断开的入口，接通后原文逐字节保留 |

三行结果都应从 `partial` 变成 `ready`。演示还要求新进程从相似编号中精确找回 `DEMO-7`，同时保留续办和验证两组要求。[查看验收方法与真实效果对照设计](./examples/README.md)。

**上个会话说测试通过，今天还能沿用吗？** 下面的命令会在临时仓库里跑一个购物车测试，分别修改说明文档、计算逻辑和测试文件。在浏览器打开 `cart.html`，可以看到协作层已接入，但有一项测试输入已改变，需要复验。

```sh
python scripts/aios.py benchmark --html cart.html
```

默认生成中文报告。可加 `--lang en`、`--lang ja` 或 `--lang ru`。请使用新文件名。命令只在临时示例中跑测试，真实项目的交接命令只记录你报告的结果和选定文件指纹。

<details>
<summary>查看故障复现时的体检报告</summary>

![查看故障复现时的体检报告](./examples/reports/cart-zh.png)

</details>

在临时项目中生成一份可直接解析的交接包，运行 `python scripts/aios.py demo --packet`。接手时用 `relay` 同时查看上次检查、决策依据、失败尝试、下一步和当前项目的检查要求。

[在检查前识别风险，保留首次结果](./docs/checks.md) · 先用演示查看哪些条件会让检查停下，再给你已批准的测试留下可复核的记录。

[按改动规划验收，在新会话复验](./docs/feedback.md) · 从任务风险定位缺失的验证，按实际记录选择下一步。

## 用两期证据复盘

从已记录的结果找出值得复验的环节。先选一项问题，补充能暴露该问题的测试，再用下一期同口径的结果核对变化。

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang zh
```

[项目复盘与持续改进](./docs/review.md)

## 在你的项目中使用

把本仓库和目标项目交给 AI，复制下面这段话。

> 帮我接入 AI Project OS。先只读检查项目规则和 Git 边界。如果我和项目都没指定记录语言，请先问我“项目日志、记忆和交接用哪种语言？中文（默认）、英语、日语还是俄语？”等我回答后再写入。展示预演，保留原有规则，只执行已授权的操作。最后用体检和一次真实任务验证。

也可以在工具包目录手动操作。把 `../notes` 换成目标项目根目录，前两条命令只读。

```sh
python scripts/aios.py detect --target ../notes
python scripts/aios.py init --target ../notes --dry-run
```

确认范围后再初始化，按体检建议补齐项目事实与版本记录。

```sh
python scripts/aios.py init --target ../notes --interactive
python scripts/aios.py doctor --target ../notes
```

首次运行 `init --interactive` 时，先选记录语言，再检查预演并确认写入。新项目把选择保存在 `docs/ai/project.json` 的 `record_language` 字段，后续会话直接沿用。脚本也可以用 `--lang zh`、`--lang en`、`--lang ja` 或 `--lang ru` 指定。

首次看到 `partial` 很正常。请核实 `docs/ai/project.json` 中的命令、工作目录和验收标准，检查入口，按项目流程提交经审阅的协作文件，再跑一次体检。`ready` 表示本地文件与 Git 检查通过。还需在实际客户端新建会话，确认它能指出测试命令和依据。

## 日常使用

在协作层根目录打开 AI，直接描述任务。例如“继续 APP-1，核对测试结果，告诉我还有什么未完成”。工具包提供以下只读检查。

```sh
python scripts/aios.py relay --target ../notes --task APP-1 --route verify
python scripts/aios.py resume --target ../notes --task APP-1
python scripts/aios.py context --target ../notes --task "继续 APP-1 并验证"
python scripts/aios.py memory --target ../notes --review
python scripts/aios.py profile --target ../notes
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/aios.py upgrade --target ../notes --dry-run
```

只想看项目需要哪些工具时，`recommend` 在本地核对依赖、已声明能力和锁定内容。它会解释候选项和替代办法，默认最多三项。跨会话复用检查结果前，请先看[如何记录输入并判断是否需要重测](./docs/maintenance.md)。

| 想做什么 | 从这里开始 |
| --- | --- |
| 识别项目文件、命令来源和缺失项 | [探测与体检](./docs/adoption.md) |
| 用 Codex、Claude Code、Cursor、GitHub Copilot 共享项目事实 | [入口预览与客户端验收](./docs/tools.md) |
| 查看加载范围、归档或恢复纠偏 | [上下文和记忆](./docs/maintenance.md) |
| 合并新版协议，保留本地定制 | [升级、冲突与回退](./docs/upgrade.md) |
| 选择项目级 Skill 或 MCP Server | [可选能力目录](./references/recommended-integrations.md) |

## 初衷与目标

个人 AI 开发工作台千人千面。AI Project OS 提供轻量的项目级底座，以项目级协作层的形式存在。不同的 AI 工具、IDE 和开发环境共享同一份最小共同基础，用它来查阅项目事实、管理已引入的能力及其风险边界、保留必要的纠偏和交接证据。

同一产品的多个仓库可共用一个父层，各自保留原生规则和 Git 历史。默认初始化只生成 8 个核心文件并补充忽略规则。项目数据、路由和日志在 `--force` 下也会保留。定制过的协议入口请先用 `upgrade` 预演。

<details>
<summary>可选能力与验证边界</summary>

`references/recommended-integrations.json` 中一个源码仓库只保留一条推荐。推荐项不自动安装或启用。先核对来源、许可证和目标路径，再按需选择。项目级默认目录为 `.agents/skills`，MCP 配置默认路径为 `.codex/config.toml`。

```sh
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

校验器对照清单和锁文件核对技能及托管配置。密钥筛查是启发式检查。运行权限、客户端是否加载、线上状态和产品验收仍需独立证据。

</details>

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
