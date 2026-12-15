# 公开源码 Skill 项目与 MCP Server 推荐

**中文** | [English](./recommended-integrations_en.md) | [日本語](./recommended-integrations_ja.md) | [Русский](./recommended-integrations_ru.md)

这份清单只做推荐，不自动安装、不自动启用，也不代替用户选择。用户明确选择后，默认安装到项目级。机器可读的事实以 `recommended-integrations.json` 为准。

项目级约定：第三方 Skill 放入项目声明的 `skill_directory`（协作层自带入口固定在 `.agents/skills/project-memory`），MCP 配置写入项目声明的 `mcp_config` 路径（模板默认 `.agents/skills` 与 `.codex/config.toml`，其他工具在 `docs/ai/capabilities.json` 里改自己的指向即可）；选择结果和版本分别记录在 `docs/ai/capabilities.json` 与 `docs/ai/capabilities.lock.json`。全局安装必须由用户明确选择。

**上游复核于 2026-12-15。** 先用项目现有工具。缺少浏览器能力时，按下面的[用途](https://github.com/microsoft/playwright-cli#playwright-cli-vs-playwright-mcp)选一个起点。

- 日常操作和截图选 Playwright CLI，连续探索页面选 Playwright MCP，分析加载性能与网络请求选 Chrome DevTools MCP。
- 用 `--tag browser` 查看选择理由和安装时所需的 ID。组合筛选时，标签和档位必须同时匹配同一个技能。

```sh
python scripts/list_recommended_integrations.py --tag browser
```

## 根据当前项目选工具

在工具包根目录运行，`PROJECT` 换成项目路径。这个离线命令先查依赖、现有能力和项目锁，再按任务筛选。默认最多推荐三项，也可能没有合适的选项。`--limit` 接受 1 到 10。查看 `alternatives`，确认现有测试能否满足需要。

```sh
python scripts/aios.py recommend --target PROJECT --task "browser test" --limit 3 --format json
```

`issues` 会提示来源迁移、锁定内容变化或功能重叠。检查基于本地目录和内置清单，无法确认线上最新版本或服务可用性。默认隐藏生产风险项。部署建议需要同时指定 `--include-production-risk` 和明确的目标，如 `deploy to Vercel`。命令不会安装、启用或部署。

## 收录方式

- **Skill 项目**：提供工作流、提示词和最佳实践，告诉 Agent 怎样完成一类工作。
- **MCP Server**：提供可调用的工具能力，让 Agent 访问浏览器、代码平台、可观测系统或数据库。
- **一个源码仓库只保留一条推荐**：仓库里的重点能力写在同一条推荐中，不重复维护仓库、维护者和许可证。

清单收录公开源码、许可证明确、维护方可识别、实现可检查的项目。许可证分为：

- **Open Source**：使用 OSI 开源许可证。
- **Source-Available**：源码可查看，但用途、竞争性使用或再分发可能受限，不等于开源。

安装前必须重新核对当前版本的源码、许可证和使用条件。大型 Skill 集合只安装选中的子 Skill，不整仓启用。

## 推荐档位

- **Baseline**：通用价值高，可以默认展示，但仍由用户决定是否安装。
- **Scenario**：只在用户目标或项目证据命中时展示。
- **Production-risk**：涉及凭据、外部写入或生产环境，只在用户明确提出对应目标时展示，执行前再次确认。

同一仓库可能包含不同档位的能力，按实际要使用的能力判断。安装仓库不代表获得外部写入或生产操作授权。

## Skill 项目

| 项目 | 档位 | 重点能力 | 推荐场景 | 仓库 | 许可证类型 | License |
| --- | --- | --- | --- | --- | --- | --- |
| Superpowers | Baseline / Scenario | 验收前验证、调试、TDD、计划、代码审查、Worktree、分支收尾 | 覆盖开发全过程的工程工作流 | [obra/superpowers](https://github.com/obra/superpowers) | Open Source | [MIT](https://github.com/obra/superpowers/blob/main/LICENSE) |
| Terminal Skills | Scenario | Docker Helper、SQL Optimizer | 容器配置与排障，或有证据的 SQL 性能问题 | [TerminalSkills/skills](https://github.com/TerminalSkills/skills) | Open Source | [Apache-2.0](https://github.com/TerminalSkills/skills/blob/main/LICENSE) |
| UI/UX Pro Max | Scenario | UI/UX Pro Max | 新界面、视觉方向、设计系统或多技术栈 UI 指导 | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Open Source | [MIT](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/LICENSE) |
| OpenSpec | Scenario | 探索、提案、实施、验证和归档（需 OpenSpec CLI，验证取决于配置） | 明确采用 OpenSpec，或项目已有 OpenSpec 工作区 | [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Open Source | [MIT](https://github.com/Fission-AI/OpenSpec/blob/main/LICENSE) |
| Vercel Agent Skills | Scenario / Production-risk | React Best Practices、Web Design Guidelines、Deploy to Vercel | React / Next.js 开发、Web 审查或 Vercel 部署 | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Open Source | [MIT](https://github.com/vercel-labs/agent-skills#license) |
| Cloudflare Skills | Scenario / Production-risk | Web Performance, `cf-cli`, Wrangler | Web 性能分析。新项目首选 cf，已有 Wrangler 配置或明确指定时保留 Wrangler | [cloudflare/skills](https://github.com/cloudflare/skills) | Open Source | [Apache-2.0](https://github.com/cloudflare/skills/blob/main/LICENSE) |
| Awesome GitHub Copilot | Scenario / Production-risk | 代码库理解、重构计划、规范提取、Harness Engineering、高风险操作验证 | 明确选择其中一个已检查的开发质量 Skill | [github/awesome-copilot](https://github.com/github/awesome-copilot) | Open Source | [MIT](https://github.com/github/awesome-copilot/blob/main/LICENSE) |
| Agent Skill Eval | Scenario | Skill 安全审计、功能评估、触发测试、版本回归和 Token 成本 | 比较 Skill 版本。需另装 skill-eval，部分评测还依赖 Claude CLI | [aws-samples/sample-agent-skill-eval](https://github.com/aws-samples/sample-agent-skill-eval) | Open Source | [MIT-0](https://github.com/aws-samples/sample-agent-skill-eval/blob/main/LICENSE) |
| Sentry Agent Plugin | Production-risk | `sentry-get-started`, `sentry-instrument`, `sentry-debug-issue` | 已授权的 SDK 接入、监控或问题诊断 | [getsentry/agent-plugin](https://github.com/getsentry/agent-plugin) | Open Source | [MIT](https://github.com/getsentry/agent-plugin/blob/main/LICENSE) / [Apache-2.0](https://github.com/getsentry/agent-plugin/blob/main/skills/sentry-get-started/SKILL.md) |
| Microsoft Skills | Scenario | `mcp-builder`, `azure-cosmos-db-py` | 开发 MCP Server 或使用 Azure Cosmos DB Python SDK | [microsoft/skills](https://github.com/microsoft/skills) | Open Source | [MIT](https://github.com/microsoft/skills/blob/main/LICENSE) |
| Agent Toolkit for AWS | Scenario | `aws-sdk-python-usage`, `aws-sdk-js-v3-usage` | 按实际使用的 AWS SDK 语言选择 | [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | Open Source | [Apache-2.0](https://github.com/aws/agent-toolkit-for-aws/blob/main/LICENSE) |
| Playwright CLI | Scenario | `playwright-cli` | 日常浏览器操作、截图和测试生成，需另备 CLI 与浏览器 | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-cli/blob/main/LICENSE) |
| Anthropic Skill Creator | Scenario | `skill-creator` | 编写和评测 Skill，避免覆盖内置同名技能。自动触发评测依赖 Claude CLI | [anthropics/skills](https://github.com/anthropics/skills) | Open Source | [Apache-2.0](https://github.com/anthropics/skills/blob/main/skills/skill-creator/LICENSE.txt) |

“重点能力”只说明推荐理由，不代表仓库完整内容。大型社区集合必须先选中并检查具体 Skill，不能整仓无条件启用。

## MCP Server

| 项目 | 档位 | 推荐场景 | 仓库 | 许可证类型 | License |
| --- | --- | --- | --- | --- | --- |
| Playwright MCP | Scenario | 需要持续保留浏览器上下文、逐步检查页面，或客户端无法运行 CLI | [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-mcp/blob/main/LICENSE) |
| Chrome DevTools MCP | Scenario | 分析 Chrome 性能轨迹、网络请求或控制台错误 | [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Open Source | [BSD-3-Clause](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/LICENSE) |
| GitHub MCP Server | Scenario | GitHub Issue、PR、Review 或 Actions 协作 | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Open Source | [MIT](https://github.com/github/github-mcp-server/blob/main/LICENSE) |
| CodeGraph | Scenario | 跨文件调用链、影响分析、架构理解或反复检索代码 | [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) | Open Source | [MIT](https://github.com/colbymchenry/codegraph/blob/main/LICENSE) |
| Semgrep MCP Server | Scenario | 确定性检查代码缺陷、安全问题、敏感信息和项目规则 | [semgrep/semgrep](https://github.com/semgrep/semgrep) | Open Source | [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) |
| Context7 | Scenario | 获取当前版本的第三方库文档和代码示例 | [upstash/context7](https://github.com/upstash/context7) | Open Source | [MIT](https://github.com/upstash/context7/blob/master/LICENSE) |
| Grafana MCP | Production-risk | 从指标、日志、Trace、告警和事件中获取线上证据 | [grafana/mcp-grafana](https://github.com/grafana/mcp-grafana) | Open Source | [Apache-2.0](https://github.com/grafana/mcp-grafana/blob/main/LICENSE) |
| SonarQube MCP Server | Scenario | SonarQube 代码质量、安全问题和 Quality Gate | [SonarSource/sonarqube-mcp-server](https://github.com/SonarSource/sonarqube-mcp-server) | Source-Available | [Sonar-Source-Available-1.0](https://github.com/SonarSource/sonarqube-mcp-server/blob/master/LICENSE) |
| Sentry MCP Server | Production-risk | 查询 Sentry Issue、Trace、Release 和项目数据 | [getsentry/toolkit](https://github.com/getsentry/toolkit) | Source-Available | [FSL-1.1-Apache-2.0](https://github.com/getsentry/toolkit/blob/main/LICENSE.md) |
| DBHub | Production-risk | 受控只读查询，支持 PostgreSQL、MySQL、MariaDB、SQL Server、Oracle、ClickHouse 和 SQLite | [bytebase/dbhub](https://github.com/bytebase/dbhub) | Open Source | [MIT](https://github.com/bytebase/dbhub/blob/main/LICENSE) |

### 更新已有项目

- [旧版 Sentry Skills](https://github.com/getsentry/sentry-agent-skills) 已停止维护。新安装选 `sentry-agent-plugin` 中的单项技能。[分发仓](https://github.com/getsentry/sentry-for-ai#distribution)采用 MIT，表中三个技能各自声明 Apache-2.0。MCP 保留 `sentry-mcp` ID，源码迁到 Toolkit，本地 stdio 优先用 `sentry mcp`。更新目录不会改动已有锁文件或启用服务。
- `microsoft-sdk-skills` 和 `aws-skills` 曾指向合集。改用表中的具体 ID。Anthropic 的许可仅适用于所选技能。复制技能不会一并安装所需的 CLI。
- GitHub MCP 从[只读模式](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md)和最少工具开始。浏览器使用隔离配置。Chrome DevTools MCP 可用 `--no-usage-statistics` 和 `--no-performance-crux` 分别关闭统计和向 CrUX 发送网址。[CodeGraph](https://github.com/colbymchenry/codegraph/blob/main/TELEMETRY.md) 的 `DO_NOT_TRACK=1` 可关闭遥测和更新查询。

### Source-Available 协议说明

- SonarQube MCP 当前许可非竞争性用途，不是 OSI 开源许可证。
- Sentry MCP 当前版本使用 FSL-1.1，每个版本发布两年后转为 Apache-2.0。

### 高风险运行要求

- Grafana、SonarQube 和 Sentry 默认从只读、最小权限凭据开始，需要外部写入时单独确认。
- DBHub 要用数据库层只读账号，并限制行数和查询时间。[历史问题 #349](https://github.com/bytebase/dbhub/issues/349) 已关闭，仍需核对实际部署版本和权限。
- Context7 会访问托管文档服务，查询中不能携带密钥、专有源码或敏感业务数据。

## 使用规则

1. 先看用户当前目标，再看项目证据；用户明确选择优先。
2. 只推荐并安装能闭合当前场景的最小能力，不因为仓库内容多就全部安装或启用。
3. 安装前重新检查仓库、当前版本许可证、维护状态和具体 Skill/MCP 内容。
4. Source-Available 项目必须确认实际用途符合许可证限制，并在安装时按准确协议名称显式确认。
5. 默认使用项目级安装；全局安装只用于明确需要跨所有项目生效的个人能力。
6. 涉及凭据、外部写入、生产读取或数据库操作时，安装不代表授权执行，执行前仍需明确确认。

## 维护清单

可按需联网运行以下命令。它通过 Git 核对上游默认分支上的路径与 README 许可标题，输出提交 SHA。不会检出或执行第三方代码。维护状态、许可条款和实际功能仍需另行复核。

```sh
python -B scripts/check_catalog_sources.py
```
