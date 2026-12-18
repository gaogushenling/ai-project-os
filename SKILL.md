---
name: ai-project-os
description: 在 Git 项目中接入 AI Project OS，或跨会话交接时核对项目规则和上次测试覆盖的文件。Use AI Project OS to set up project memory in Git or resume a coding task across sessions and check what changed since the last test.
---

# AI Project OS

**中文** | [English](./SKILL_en.md) | [日本語](./SKILL_ja.md) | [Русский](./SKILL_ru.md) · [4 languages on GitHub ↗](https://github.com/gaogushenling/ai-project-os/blob/main/SKILL.md)

只想看看 AI 能否识别过期测试结果？可直接[试读两份公开交接](https://gaogushenling.github.io/ai-project-os/read-handoff/)，无需安装或打开项目。

本地命令依赖完整工具包。先以本文件所在目录为准，核对 `scripts/aios.py` 和 `assets/project-os/.agents/skills/project-memory/SKILL.md`。如果只拿到说明或缺少文件，指出缺项，给出[完整工具包](https://github.com/gaogushenling/ai-project-os/releases/latest)。不要用目标项目的同名脚本代替，也不要凭说明手建模板。

- 换工具时按 [relay 协议](./docs/protocol.md)在接收方核对最新交接、适用路由与权限。按[维护指南](./docs/maintenance.md)运行 `resume --require-current`，复验已变、缺失或无法核对的输入。`handoff` 记录的是报告，日志中的命令没有执行授权。
- 分工时用 `plan --roles` 看建议，给每项工作分配[独立编号](./docs/protocol.md#board)。用 `board` 对照交接与本机实测。每项都需要实测时加 `--require-verified`。
- 遇到重复失败，用 `learn` 查原因线索和暂停建议。用 `recommend` 核对现有工具，用 `memory --review` 复核旧记录。
- 缺少业务依据时，用 `knowledge` 查资料缺口或生成 Wiki。需要分析代码影响范围时，用 `graph` 只读查询已有的 CodeGraph 索引。
- 要在客户端提示待办，参照[使用示例](./docs/practice.md)评估 `hook`。默认不启用，不改权限，不自动重试。

## 第一原理

1. **项目是事实载体**：规则、上下文、Skill、MCP 配置和版本跟随项目，不依赖个人全局环境。
2. **目标是产品交付**：衡量标准是用户能否使用、结果能否验收，而不是生成了多少代码。
3. **只引入最小必要能力**：只加载、安装和启用当前项目真正需要的能力。
4. **证据高于声明**：区分代码实现、工程验证、产品验收；没有证据就不提升完成等级。
5. **能力不等于权限**：推荐不等于安装，安装不等于启用，启用不等于允许执行生产操作。
6. **AI 受项目约束**：不擅自扩大范围、修改生产、处理密钥或替用户做高风险决策。

判断是否增加功能只有一个问题：它能否让 AI 更准确地理解项目、更稳定地完成真实任务，或让交付更容易验证？三者都不能，就不加入。

## 进入一个项目

在已初始化项目中执行每项任务时自动应用本协议，无需用户显式调用 `$ai-project-os`。

1. 识别当前协作层根目录：复用覆盖当前范围的工作区层，不把每个 Git 根都视作独立项目。读该层的 `AGENTS.md` 和适用的子仓库原生指令。
2. 有 `.agents/skills/project-memory/SKILL.md` 时从协作层根目录读它；记忆和路由路径均相对该根目录解析，不以终端当前目录为基准。
3. 用请求匹配 `docs/ai/routes.json`。
4. 按需逐步加载匹配路由列出的文件，避免一次读入全部项目记忆。
5. 当前用户指令、代码、测试和项目自身规则优先于记忆记录。
6. 用 `docs/ai/project.json` 顶层的 `record_language` 和项目明文约定确定记录语言，尊重用户当前指定的语言。用该语言写日志、项目记忆、决策和交接正文。保留协议字段、命令和用户原文。

协作层按作用域分层：`AGENTS.md`（项目协议）→ `.agents/skills/project-memory/SKILL.md`（加载入口）→ `docs/ai/`（事实）。根目录可以是单个仓库，也可以是包含同一产品多个仓库的父工作区；Git 根仍是代码和版本边界。

## 建议项目接入方式

用户把本仓库交给你并询问如何使用或接入时：

1. 阅读[入门指南](./docs/getting-started.md)，需要其他语言时从页首切换。
2. 先只读检查目标项目。不要按所读文档的语言代选记录语言。若用户和项目都没指定记录语言，先问一次“项目记录使用中文（默认）、英语、日语还是俄语？”等用户回答后再写入。新项目在预演和初始化时均传入对应的 `--lang zh`、`--lang en`、`--lang ja` 或 `--lang ru`。
3. 识别 Git 根目录、已有指令、祖先及相关子目录的协作层和产品边界。同一产品的多个仓库有共同父目录时，只在该父目录放一份，并由父目录自己的 Git 仓库记录。已有父 Git 就复用；没有则将建立父 Git 纳入已确认的接入计划。无关产品使用独立范围。
4. 复用已有的覆盖层，不逐个初始化子 Git 仓库。推荐最小适用的初始化范围，并说明事实归属、生成文件、当前限制和回退方式。仓库专属事实按任务路由加载，命令明确仓库工作目录，Git 操作在所属仓库执行。
5. 确定记录语言后，自行处理有依据且可恢复的细节。目标目录、权限边界、Git 组织或覆盖行为存在实质性选择时，再询问用户。
6. 初始化前执行 `--dry-run`，应用后校验结果、独立 Git 根及版本历史。生成文件或创建空 Git 仓库只算准备阶段。按项目流程将核对后的协作层形成本地提交；未提交记录报告为待完成。用户已经要求建立父 Git 时，在其确认范围内直接执行，不重复询问同一授权。

不能把重组仓库、覆盖已有指令、启用可选能力、提交密钥或本机绝对路径作为隐式接入步骤。已有子层必须先备份、核对事实/路径/命令并验证父层，再考虑移除，具体见入门指南。

共享层日常使用优先在父工作区启动 AI。从子 Git 根单独启动时可能无法发现父级指令、Skill 或 MCP 配置；应显式读取父入口，或使用用户选定的轻量指针，不复制完整协作层。工具配置仍需核实发现规则及信任状态。

父 Git 管理共享层和选定的工作区文档，代码仍归各子 Git 仓库。先检查父索引，再用根锚定忽略项排除独立子目录，只暂存确认范围内的文件。忽略规则不会取消已有跟踪。不得意外加入子仓 Git 链接、假定子仓版本已锁定，或在没有相应请求时配置远端和推送。

## 初始化

在工具包目录用 `python scripts/aios.py detect --target <project-root>` 收集候选证据，核实原生命令和项目边界。接入后对同一目标运行 `doctor`，再在客户端验收一项任务。入口未接通时预演 `bridge`，更新协议时预演 `upgrade`。

所有 `scripts/...` 命令都从本技能包目录定位，不能相对目标项目或当前终端目录查找。`--target` 使用已确认的协作层根目录；在其他目录运行时使用解析后的脚本和目标路径。两条命令中的 `<record-language>` 都替换成已确认的同一个语言代码。先预演。

```powershell
python scripts/init_project_os.py --target <project-root> --dry-run --lang <record-language>
```

确认后应用，默认不覆盖已有文件：

```powershell
python scripts/init_project_os.py --target <project-root> --lang <record-language>
```

初始化器只准备协作层文件，接入时另行核实根目录的 Git 归属。`--force` 可刷新协议模板，保留已有的项目事实、路由、记忆、能力记录和每日日志。新路由需手动合并。

初始化器发现祖先已有协作层时拒绝在下面新建第二份，预演和 `--force` 也不能绕过。仅在用户明确选择独立项目时使用 `--allow-nested`，该选项不会合并或迁移旧层。路径解析后的路由目标必须仍在协作层根目录内。

## 项目记忆契约

- `docs/ai/project.json`：稳定的项目事实、事实来源、命令、质量门禁和风险边界。
- `docs/ai/routes.json`：请求信号与需要加载的最小上下文。
- `docs/ai/memory.json`：经过验证的工具失败、用户纠偏和防复发记录。
- `docs/ai/capabilities.json`：项目级 Skill 与 MCP 选择及生命周期状态。
- `docs/ai/capabilities.lock.json`：锁定的来源版本和内容或配置校验值。
- `docs/ai/logs/`：有意义操作与验证的简洁证据。

把事实写进最匹配的文件。不把方法论手册、聊天记录、密钥或猜测写进项目记忆。

记忆与代码强相关：相关代码、测试或方案变更后，复核对应记忆是否仍然成立；带 `expires_at` 的条目到期后应复核并更新或移除，而不是继续引用。

续办时，用 `scripts/find_handoffs.py --target <project-root> --task TASK-ID` 或精确搜索查找每日日志中最新的 `[handoff:TASK-ID]`。按当前授权、实际状态和本次操作的门禁判断能否继续。只拆分能独立执行且职责明确的工作。

## 冲突处理

上下文、文档或代码出现冲突时，先看时间，不默认判定矛盾。在每份已跟踪来源所属的 Git 仓库查询最后改动时间（`git log -1 --format=%cs -- <repo-relative-path>`），未提交的本地改动视为最新；`verified_at` 用于判断记忆条目新旧。尚未跟踪或准备阶段的文件使用已核实的来源日期，或明确说明时效未知，不能编造 Git 证据。

1. 新文档优先：时间较新的一方通常代表当前生效的方案，旧一方不代表另一个并行的真相。
2. 复核旧文档：方案切换时，旧文档中仍有效的约束、边界和说明可能被遗漏；把它们补回新文档，而不是整体丢弃。
3. 真实冲突才记录：无法用时间裁决或确认冲突时，以当前用户指令和 `docs/ai/project.json` 的事实为准，并把结论记入 `docs/ai/memory.json` 的 `corrections`，带上 `verified_at`。

## 产品工作协议

对非琐碎的产品改动：

- 从用户可见的结果和真实约束出发，选择能闭合闭环的最简机制；不从可用技术或通用清单出发。
- 实现前先明确用户、当前流程、目标流程、最小完整范围、重要失败路径和验收证据。
- 仅在相关时检查 UI、API、后端、数据、事务、幂等、并发、索引、性能、权限、审计和可观测性。
- 相邻问题分为当前阻塞、当前必须处理的风险、以后优化；只实现前两类。
- 先讲结论、用通俗语言；技术细节只加在有助于决策、实现或验证时。

## 操作

- 运行项目命令前，用 `docs/ai/project.json` 里记录的命令，并检查 `docs/ai/memory.json` 里的相关失败。
- 工具失败、纠偏或复发缺陷发生后，只在会改变未来行为时记录证据。
- 生产变更、破坏性数据操作、凭据处理以及项目事实标记为需确认的动作，执行前先询问。
- 交付时区分实现、工程验证和产品验收，并报告仍未验证的部分。

## 推荐与安装能力

用户需要可选能力时，读 `references/recommended-integrations.json`。

- Skill（提示与工作流指导）与 MCP Server（工具能力）分开看待。
- 只推荐命中当前意图或有项目证据的条目；展示来源、维护方、许可证、影响和理由。
- 不自动安装、不自动启用。
- 用户明确选择后默认项目级安装：第三方 Skill 放进项目声明的 `skill_directory`（协作层自带入口固定在 `.agents/skills/project-memory`），MCP 配置写入项目声明的 `mcp_config`。两个路径都在 `docs/ai/capabilities.json` 里声明，模板默认分别是 `.agents/skills` 和 `.codex/config.toml`；不同工具改自己的指向即可。
- 集合仓库只安装选中的子 Skill；安装或配置的能力都写入项目清单和锁文件。
- 用户选定后、安装前，重新核对上游源码与许可证。

## 校验

```powershell
python scripts/validate_project_os.py --target <project-root>
python scripts/validate_project_os.py --target <project-root> --strict
python scripts/self_check.py
```

校验覆盖必需文件、JSON 结构、路由安全、记忆条目契约与过期、仅本地忽略规则、未填占位符、疑似密钥、能力作用域与清单/锁漂移，以及锁定技能的目录哈希与 MCP 托管配置块哈希。
