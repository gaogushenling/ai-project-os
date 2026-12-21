# 更新说明

**中文** | [English](./CHANGELOG_en.md) | [日本語](./CHANGELOG_ja.md) | [Русский](./CHANGELOG_ru.md)

## 4.0.0

2026-12-21

[本地工作台](./docs/team.md#dashboard) · 打开一个离线页面，查看谁在处理任务、卡在哪里、下一步做什么。

## 3.9.0

2026-12-21

[规则对照与回退](./docs/team.md#trial) · 追踪一条新规则能否减少返工，发现首轮通过率下降或成本上升时提示复核。

## 3.8.0

2026-12-21

[工作流与返工](./docs/team.md#flow) · 从需求、修复、重构或评审模板开始，按依赖关系安排工作，保留无关任务的成果。

## 3.7.0

2026-12-21

[并行开发与评审](./docs/team.md#worktrees) · 查看多个工作树改了哪些相同文件，把退回意见交给具体负责人。

## 3.6.0

2026-12-18

| 想查什么 | 从哪里看 |
| --- | --- |
| 哪项任务还不能交接？ | `board` 把进度和本机检查结果放在一起。前置任务未通过，依赖它的任务也会标为等待。 |
| 同一个错误为什么又出现？ | `learn` 按失败信号归类，标出推测和未知原因。改进草案列出依据、适用范围、复验和回退方法，交给人审。`capture --retry-limit` 可拦住条件不变的重复失败。 |
| 项目里这个词怎么定义？ | `knowledge` 从业务术语和规则索引中按任务、失败线索选出阅读材料，标出缺失、冲突、到期或来源已变的条目，也能生成 Markdown 项目 Wiki。 |
| 用了哪个工具，效果如何？ | `learn --tools` 汇总明确关联到 Skill 或 MCP 的实测记录，区分缺测和小样本。通过率不能证明因果。 |
| 换工具后从哪里接手？ | `graph` 只读查询已有的 CodeGraph 索引，定位跨文件引用。`hook` 可在兼容客户端触发 `SessionStart` 或 `Stop` 时生成交接提醒。 |

[查看示例和使用条件](./docs/practice.md)

## 3.5.0

接口还在等联调，页面已经做完。现在用一张表就能看到两边的进度、谁来接手、哪项复核得等一等。清单按需使用，原有的单任务交接照常工作。 [试用分工表](./docs/protocol.md#board)

```sh
python scripts/aios.py board --demo --format markdown
```

## 3.4.0

工具包 v3.4.0 沿用 3.2.0 协作模板和 Relay v1。已有 3.2.0 模板的项目只需更新工具包，保留现有项目文件，无需执行初始化或升级。

新增只读 `snapshot`。无需初始化或创建日志即可在一个终端中查看哪些文件有变化，也可在新会话里核对整组指纹。 [用自己的文件试一次，无需初始化](./docs/getting-started.md#snapshot)

## 3.3.0

工具包 v3.3.0 沿用 3.2.0 协作模板和 Relay v1。已有 3.2.0 模板的项目只需更新工具包，保留现有项目文件，无需执行初始化或升级。

提供经过解压验证的 ZIP 和中英日俄四语反馈入口，未跑通示例也可反馈。 [没跑通？反馈卡点](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md)

从项目内运行探测和预演时，CLI 不再生成 Python 缓存。缺少初始化模板时会在写入前列出缺失文件。

在子仓用 `detect --check-parents` 或 `doctor --check-parents` 查找可能的上级协作层。 [Codex 和 Copilot 在子仓里能读到什么？](./examples/cases/README.md#client-discovery)

## 3.2.0

交互式初始化确认写入后自动体检，按记录语言给出下一步。保留既有规则、语言和历史，跳过配置了内容过滤器的自动 Git 状态核对。新增四语交互演示、25 秒字幕回放、跨客户端交接案例和试用反馈入口。 [实测案例](./examples/cases/README.md)

## 3.1.0

首次接入会询问项目记录语言，默认中文。日志、项目记忆和交接正文沿用保存的选择。旧项目配置和历史记录保持原样。 [中文](./docs/getting-started.md)

## 3.0.1

分开显示本次执行结果和可复用的验收证据。复验只探测交接输入涉及的仓库及其上级，保留整仓检查。 [复验报告](./docs/feedback.md)

## 3.0.0

2.4 按风险分配工作。2.5 列出边界、界面、契约和回退检查。2.6 重新核对交接与依赖仓。3.0 将最新实测结果与当前输入关联，并生成四语离线报告。 [按改动规划验收，在新会话复验](./docs/feedback.md)

## 2.3.0

2.1 增加执行前检查。2.2 采集真实命令结果并按字段解释首验覆盖。2.3 分开统计重试、复发和长期有效的经验。 [在检查前识别风险，保留首次结果](./docs/checks.md)

## 2.0.0

- 新增多仓首验汇总、跨会话恢复核对和分期复盘，修复轮次重置、别名重复计数和跨时区日期偏差。 [用两期证据复盘](./docs/review.md)
- 保留 Relay v1 与观测记录 v1，支持从 1.3 和 1.4 升级及回退。

## 1.4.0

- 记录首次验收、重复错误、恢复判断和用量，真实任务、历史回放和演示分别统计。 [用真实任务衡量效果](./docs/outcomes.md)
- `observe` · `metrics --demo` · `metrics --stdin`

## 1.3.0

- 为多仓工作区增加归属检查、按段检索和可选的本地分词统计。 [多仓项目实战](./docs/workspace.md)
- 支持原生入口增量接入、Skill 换行兼容和深度交接检查。记忆复核区分重复错误、潜在冲突和触发词重叠。
- `ai-project-os/relay/v1` · `Python 3.11+`

## 1.0.0

- 引入[交接协议 v1](./docs/protocol.md)、JSON Schema 和独立读取示例。`relay` 核对接收方的规则、任务和输入，`handoff` 可记录决策依据和历史尝试。
- `profile` 给出候选依赖关系和本地能力健康信息。`case-study` 用[四次公开提交](./examples/history/README.md)验证交接判断。
- 支持从 0.3.0、0.2.0 和 be6078b [预演升级、检查差异及回退](./docs/upgrade.md)。

## 0.3.0

- `handoff` 记录用户报告的检查结果和所选文件的 SHA-256 指纹，不执行检查命令。`resume --require-current --task CART-7` 仅在该任务的最新交接报告通过、且所选文件内容均未变时返回成功。仍需单独确认实际验收结果。
- `doctor --deep` 增加离线体检。需要本地 HTML 报告时，使用 `doctor --deep --html report.html`。
- `recommend` 根据本地项目、任务和现有能力提出建议，不自动安装或启用工具。[推荐目录](./references/recommended-integrations.md)更新了 Sentry、Microsoft 和 AWS 技能来源，并区分 Playwright CLI、Playwright MCP 和 Chrome DevTools MCP 的用途。
- `memory --review` 标出过期记录、关联文件变化、无效引用和潜在冲突。对于重复纠偏，它会建议何时补回归测试或提出项目规则，供人工复核。原记录和规则保持不变。
- `context --budget 4000 --route default` 按估算的 token 预算将完整文件依次分批，标出单独超限的文件，保留所有必读项和检查要求。
- `init --interactive` 先展示计划，明确确认后才写入。直接回车即取消。
- `benchmark` 在临时仓库中离线重放合成购物车故障，对比仅依据历史与核对文件指纹时误用通过记录的情况。`benchmark --pairs pairs.json` 汇总用户提供的配对观测数据。合成示例不运行模型，无法据此推断节省的时间或 token。
- [升级到 `0.3.0`](./docs/upgrade.md) 支持按标记识别 `0.2.0`，继续兼容 `be6078b`。先预演并审查本地定制，应用后保留回退 ID。

## 0.2.0

在新检出的仓库里使用 Git 与 Python 3.11+ 运行 `python scripts/aios.py demo`。无需安装依赖，原脚本入口继续有效。

- [探测与体检](./docs/adoption.md)核对项目证据、指令入口、仓库归属及提交状态。先运行 `detect` 与 `doctor`。
- [各客户端共享同一份协作层](./docs/tools.md)。按需添加 Codex、Claude Code、Cursor 和 GitHub Copilot 的入口，保留原有指令。
- [按任务检查上下文与记忆](./docs/maintenance.md)。审阅过期、重复和潜在冲突项，按编号预演归档与恢复。
- 交接保留验收条件与证据。小任务由一名执行者完成，大任务保留必要的独立复核与一名集成负责人。
- [从 be6078b 预演升级](./docs/upgrade.md)。审核两份协议的差异，并保留本地恢复编号。项目数据和定制路由继续保留。

### 兼容范围

数据结构保持第 1 版。协议来源不明时需人工比较。客户端实际加载行为需要单独验收。[离线示例](./examples/README.md)检查本地接入效果，无法评估模型表现。
