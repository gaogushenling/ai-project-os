# Recommended public-source Skill projects and MCP Servers

[中文](./recommended-integrations.md) | **English** | [日本語](./recommended-integrations_ja.md) | [Русский](./recommended-integrations_ru.md)

This catalog only recommends: recommendations are never installed or enabled automatically, and never replace the user's choice. After an explicit user choice, installation defaults to project scope. The machine-readable facts live in `recommended-integrations.json`.

Project-level conventions: third-party skills go into the project's declared `skill_directory` (the collaboration layer's own entry stays fixed at `.agents/skills/project-memory`), and MCP configuration goes into the project's declared `mcp_config` path (template defaults `.agents/skills` and `.codex/config.toml`; other tools change their own pointers in `docs/ai/capabilities.json`). Choices and revisions are recorded in `docs/ai/capabilities.json` and `docs/ai/capabilities.lock.json` respectively. Global installation requires an explicit user choice.

**Sources reviewed on 2026-12-15.** Check existing tools first. If a browser capability is missing, [choose by task](https://github.com/microsoft/playwright-cli#playwright-cli-vs-playwright-mcp).

- Use Playwright CLI for routine actions and screenshots, Playwright MCP for ongoing exploration, or Chrome DevTools MCP for performance and network diagnostics.
- Use `--tag browser` to see recommendations and their IDs. Combined filters match the tag and tier on the same skill.

```sh
python scripts/list_recommended_integrations.py --tag browser
```

## Choose tools for this project

From the kit root, replace `PROJECT` with your project path. The offline matcher checks dependencies, existing capabilities and locks before filtering by task. It returns at most three suggestions by default and may return none. Set `--limit` to 1–10. Look at `alternatives` to see whether existing tests suffice.

```sh
python scripts/aios.py recommend --target PROJECT --task "browser test" --limit 3 --format json
```

Review `issues` for source migrations, drift and overlapping capabilities. Local checks cannot establish the latest upstream version or service availability. Production-risk suggestions are hidden by default. Deployment recommendations require both `--include-production-risk` and a specific request such as `deploy to Vercel`. This command never installs, enables or deploys tools.

## Admission

- **Skill projects**: provide workflows, prompts, and best practices — they tell an agent how to do a class of work.
- **MCP Servers**: provide callable tool capabilities — they let an agent access browsers, code platforms, observability systems, or databases.
- **One recommendation per source repository**: the repository's highlighted capabilities are written into the same recommendation, without duplicating repository, maintainer, and license metadata.

The catalog lists projects with public source, explicit licenses, identifiable maintainers, and inspectable implementations. License kinds:

- **Open Source**: uses an OSI open-source license.
- **Source-Available**: source is viewable, but use, competitive use, or redistribution may be restricted; not the same as open source.

Always re-verify the current version's source, license, and terms before installation. Large skill collections install only the selected child skill, never the whole repository.

## Recommendation tiers

- **Baseline**: broadly useful and safe to show by default, but the user still decides whether to install.
- **Scenario**: shown only when the user's goal or project evidence matches.
- **Production-risk**: involves credentials, external writes, or production environments; shown only when the user states the corresponding goal, with confirmation again before execution.

The same repository may contain capabilities of different tiers; judge by the capability actually used. Installing a repository grants no external-write or production-operation authorization.

## Skill projects

| Project | Tier | Highlighted capabilities | Recommended when | Repository | License kind | License |
| --- | --- | --- | --- | --- | --- | --- |
| Superpowers | Baseline / Scenario | Verification before completion, debugging, TDD, planning, code review, worktrees, branch finishing | An engineering workflow covering the full development process | [obra/superpowers](https://github.com/obra/superpowers) | Open Source | [MIT](https://github.com/obra/superpowers/blob/main/LICENSE) |
| Terminal Skills | Scenario | Docker Helper, SQL Optimizer | Container configuration and troubleshooting, or evidenced SQL performance issues | [TerminalSkills/skills](https://github.com/TerminalSkills/skills) | Open Source | [Apache-2.0](https://github.com/TerminalSkills/skills/blob/main/LICENSE) |
| UI/UX Pro Max | Scenario | UI/UX Pro Max | New interfaces, visual direction, design systems, or multi-stack UI guidance | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Open Source | [MIT](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/LICENSE) |
| OpenSpec | Scenario | Explore, propose, apply, verify and archive with the OpenSpec CLI. Check the verification profile. | Explicit OpenSpec adoption, or an existing OpenSpec workspace | [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Open Source | [MIT](https://github.com/Fission-AI/OpenSpec/blob/main/LICENSE) |
| Vercel Agent Skills | Scenario / Production-risk | React Best Practices, Web Design Guidelines, Deploy to Vercel | React / Next.js development, web review, or Vercel deployment | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Open Source | [MIT](https://github.com/vercel-labs/agent-skills#license) |
| Cloudflare Skills | Scenario / Production-risk | Web Performance, `cf-cli`, Wrangler | Web performance and Workers. Prefer cf for new projects, keep Wrangler for existing configs or explicit requests | [cloudflare/skills](https://github.com/cloudflare/skills) | Open Source | [Apache-2.0](https://github.com/cloudflare/skills/blob/main/LICENSE) |
| Awesome GitHub Copilot | Scenario / Production-risk | Codebase understanding, refactoring plans, spec extraction, Harness Engineering, high-risk operation verification | Explicit selection of one checked development-quality skill | [github/awesome-copilot](https://github.com/github/awesome-copilot) | Open Source | [MIT](https://github.com/github/awesome-copilot/blob/main/LICENSE) |
| Agent Skill Eval | Scenario | Skill security auditing, capability evaluation, trigger testing, version regression, token cost | Compare skills using a separate skill-eval CLI. Some evaluations also need the Claude CLI | [aws-samples/sample-agent-skill-eval](https://github.com/aws-samples/sample-agent-skill-eval) | Open Source | [MIT-0](https://github.com/aws-samples/sample-agent-skill-eval/blob/main/LICENSE) |
| Sentry Agent Plugin | Production-risk | `sentry-get-started`, `sentry-instrument`, `sentry-debug-issue` | Approved SDK setup, instrumentation or issue diagnosis | [getsentry/agent-plugin](https://github.com/getsentry/agent-plugin) | Open Source | [MIT](https://github.com/getsentry/agent-plugin/blob/main/LICENSE) / [Apache-2.0](https://github.com/getsentry/agent-plugin/blob/main/skills/sentry-get-started/SKILL.md) |
| Microsoft Skills | Scenario | `mcp-builder`, `azure-cosmos-db-py` | Build an MCP server or use Azure Cosmos DB in Python | [microsoft/skills](https://github.com/microsoft/skills) | Open Source | [MIT](https://github.com/microsoft/skills/blob/main/LICENSE) |
| Agent Toolkit for AWS | Scenario | `aws-sdk-python-usage`, `aws-sdk-js-v3-usage` | Choose the skill for the AWS SDK in use | [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | Open Source | [Apache-2.0](https://github.com/aws/agent-toolkit-for-aws/blob/main/LICENSE) |
| Playwright CLI | Scenario | `playwright-cli` | Routine browser actions, screenshots and test generation. Requires a separate CLI and browser | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-cli/blob/main/LICENSE) |
| Anthropic Skill Creator | Scenario | `skill-creator` | Author and evaluate skills. Avoid overriding a built-in creator. Trigger evaluations use the Claude CLI | [anthropics/skills](https://github.com/anthropics/skills) | Open Source | [Apache-2.0](https://github.com/anthropics/skills/blob/main/skills/skill-creator/LICENSE.txt) |

"Highlighted capabilities" only explains the recommendation; it is not the repository's full content. Large community collections must first select and inspect the specific skill — never enable the whole repository unconditionally.

## MCP Servers

| Project | Tier | Recommended when | Repository | License kind | License |
| --- | --- | --- | --- | --- | --- |
| Playwright MCP | Scenario | Persistent browser context, iterative inspection or clients without shell access | [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-mcp/blob/main/LICENSE) |
| Chrome DevTools MCP | Scenario | Investigate Chrome performance traces, requests or console errors | [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Open Source | [BSD-3-Clause](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/LICENSE) |
| GitHub MCP Server | Scenario | GitHub Issue, PR, review, or Actions collaboration | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Open Source | [MIT](https://github.com/github/github-mcp-server/blob/main/LICENSE) |
| CodeGraph | Scenario | Cross-file call chains, impact analysis, architecture understanding, or repeated code search | [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) | Open Source | [MIT](https://github.com/colbymchenry/codegraph/blob/main/LICENSE) |
| Semgrep MCP Server | Scenario | Deterministic checks for code defects, security issues, sensitive information, and project rules | [semgrep/semgrep](https://github.com/semgrep/semgrep) | Open Source | [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) |
| Context7 | Scenario | Current-version third-party library docs and code examples | [upstash/context7](https://github.com/upstash/context7) | Open Source | [MIT](https://github.com/upstash/context7/blob/master/LICENSE) |
| Grafana MCP | Production-risk | Production evidence from metrics, logs, traces, alerts, and events | [grafana/mcp-grafana](https://github.com/grafana/mcp-grafana) | Open Source | [Apache-2.0](https://github.com/grafana/mcp-grafana/blob/main/LICENSE) |
| SonarQube MCP Server | Scenario | SonarQube code quality, security issues, and Quality Gate | [SonarSource/sonarqube-mcp-server](https://github.com/SonarSource/sonarqube-mcp-server) | Source-Available | [Sonar-Source-Available-1.0](https://github.com/SonarSource/sonarqube-mcp-server/blob/master/LICENSE) |
| Sentry MCP Server | Production-risk | Query Sentry issues, traces, releases, and project data | [getsentry/toolkit](https://github.com/getsentry/toolkit) | Source-Available | [FSL-1.1-Apache-2.0](https://github.com/getsentry/toolkit/blob/main/LICENSE.md) |
| DBHub | Production-risk | Controlled read-only queries across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, ClickHouse and SQLite | [bytebase/dbhub](https://github.com/bytebase/dbhub) | Open Source | [MIT](https://github.com/bytebase/dbhub/blob/main/LICENSE) |

### Updating existing projects

- [Legacy Sentry Skills](https://github.com/getsentry/sentry-agent-skills) are retired. Select individual skills from `sentry-agent-plugin` for new setups. The [distribution](https://github.com/getsentry/sentry-for-ai#distribution) uses MIT. Each of the three skills declares Apache-2.0. The `sentry-mcp` ID now points to Toolkit. Prefer `sentry mcp` for local stdio. Refreshing the catalog leaves locks and enabled services unchanged.
- Replace the collection IDs `microsoft-sdk-skills` and `aws-skills` with the individual IDs above. The Anthropic license applies only to the selected skill. Copying a skill leaves CLI installation separate.
- Start GitHub MCP with [read-only access](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md) and minimal tools. Use isolated browser profiles. Chrome DevTools MCP supports `--no-usage-statistics` and `--no-performance-crux` to disable usage reporting and URL sharing with CrUX respectively. For [CodeGraph](https://github.com/colbymchenry/codegraph/blob/main/TELEMETRY.md), `DO_NOT_TRACK=1` disables telemetry and update checks.

### Source-Available license notes

- SonarQube MCP currently licenses non-competitive use; it is not an OSI open-source license.
- Sentry MCP currently uses FSL-1.1; each release converts to Apache-2.0 two years after release.

### High-risk operation requirements

- Grafana, SonarQube, and Sentry start with read-only, least-privilege credentials by default; external writes require separate confirmation.
- Use database-level read-only credentials for DBHub with row limits and timeouts. [Issue #349](https://github.com/bytebase/dbhub/issues/349) is closed. Check the version and privileges in use.
- Context7 accesses a hosted documentation service; queries must not carry secrets, proprietary source, or sensitive business data.

## Usage rules

1. Start from the user's current goal, then project evidence; an explicit user choice wins.
2. Recommend and install only the minimum capability that closes the current scenario; do not install or enable everything just because the repository contains a lot.
3. Before installation, re-check the repository, the current license, maintenance status, and the specific skill or MCP content.
4. Source-Available projects must confirm the intended use complies with the license restrictions, and be accepted explicitly by exact license name at installation.
5. Default to project-level installation; global installation is only for personal capabilities that genuinely need to apply across all projects.
6. For credentials, external writes, production reads, or database operations, installation does not authorize execution — confirm explicitly before running.

## Maintaining the catalog

Run this optional online check to inspect paths and README license headings on each default branch. It reports commit SHAs without checking out or running upstream code. Review maintenance, license terms and functionality separately.

```sh
python -B scripts/check_catalog_sources.py
```
