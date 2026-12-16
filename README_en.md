# AI Project OS

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**Pick up a task in a fresh session.** Keep project rules, test commands and handoff evidence in Git so the next developer or coding agent can see what changed and what still needs checking.

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · Standard-library core · [Apache-2.0](./LICENSE)

[Getting started](./docs/getting-started_en.md) · [Three examples](./examples/README_en.md) · [Client setup](./docs/tools_en.md) · [Release notes](./CHANGELOG_en.md) · [Protocol v1](./docs/protocol_en.md) · [Public project case study](./examples/history/README_en.md)

[Locate a passage, check file ownership and migrate existing locks](./docs/workspace_en.md) · [Measure real task outcomes](./docs/outcomes_en.md) · [Review two periods of evidence](./docs/review_en.md) · v3.1.0

## Try a handoff offline

All you need is Git and Python. The demo runs in temporary directories without a model or API key.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

| Scenario | Question | Passing result |
| --- | --- | --- |
| Single repository | Will a fresh clone contain the rules? | Doctor finds the shared files in Git history. |
| Multi-repository workspace | Can an API and web client share a layer? | Parent Git tracks no child code or Git links. |
| Existing project | Can we keep native instructions? | Doctor spots a missing link. Connecting it preserves the original bytes. |

Look for `partial -> ready` on all three lines. A fresh process also has to find the exact handoff for `DEMO-7` among similar IDs and keep both resume and verification gates. [See the checks and design a real comparison](./examples/README_en.md).

**The last session said the tests passed. Can you still rely on that result?** This command runs a cart test in a temporary Git repository and changes the docs, code and test in separate steps. Open `cart.html` to see why a project with a healthy setup can still need a retest.

```sh
python scripts/aios.py benchmark --html cart.html
```

The report defaults to Chinese. Add `--lang en` for English, `--lang ja` for Japanese or `--lang ru` for Russian. Use a new file name. The demo runs a fixed test. In your project, handoff records the reported result and selected file fingerprints.

<details>
<summary>Preview the report at the regression step</summary>

![Preview the report at the regression step](./examples/reports/cart-en.png)

</details>

Run `python scripts/aios.py demo --packet` to generate a machine-readable handoff in a temporary project. Use `relay` to see the last check, rationale, failed attempts, next action and current gates together.

[Check conditions and preserve first attempts](./docs/checks_en.md) · Try the offline example, then record the result of an approved check.

[Plan checks and resume in a fresh session](./docs/feedback_en.md) · Prioritize missing checks using the latest run and the actual inputs.

## Review two periods of evidence

Choose one observed problem, add a check that would catch it, and compare the next period with the same measurement rules.

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang en
```

[Reviewing outcomes over time](./docs/review_en.md)

## Bring it to your project

Give your coding agent this repository and the target project, then paste this request.

> Set up AI Project OS here. Inspect project rules and Git boundaries without writing files. If neither I nor the project has set a record language, ask me first, “Which language should we use for logs, memory and handoffs? Chinese (default), English, Japanese or Russian?” Wait for my answer before writing. Show the preview, preserve local rules and carry out only authorized changes. Run Doctor and verify one real task.

For manual setup, run the next two read-only commands from the kit checkout. Replace `../notes` with your project root.

```sh
python scripts/aios.py detect --target ../notes
python scripts/aios.py init --target ../notes --dry-run
```

After reviewing the scope, create the layer and check what is left to do.

```sh
python scripts/aios.py init --target ../notes --interactive
python scripts/aios.py doctor --target ../notes
```

On a new project, `init --interactive` asks for the record language before showing the preview and requesting confirmation. It saves the choice as `record_language` in `docs/ai/project.json` for future sessions. Scripts can specify `--lang zh`, `--lang en`, `--lang ja` or `--lang ru`.

Expect `partial` on first setup. Verify commands, working directories and acceptance criteria in `docs/ai/project.json`, review the entry point and commit the approved layer files under the project's own workflow. Run Doctor again. A `ready` result covers local files and Git. Start a new client session and ask it to identify the test command and its source.

## Daily use

Open the collaboration root and state the task normally. Try “Resume APP-1, check the tests and tell me what remains.” Inspect the underlying evidence with read-only commands.

```sh
python scripts/aios.py relay --target ../notes --task APP-1 --route verify
python scripts/aios.py resume --target ../notes --task APP-1
python scripts/aios.py context --target ../notes --task "resume APP-1 and test"
python scripts/aios.py memory --target ../notes --review
python scripts/aios.py profile --target ../notes
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/aios.py upgrade --target ../notes --dry-run
```

Use `recommend` to inspect dependencies, declared tools and locks offline. It suggests up to three options by default, with reasons and alternatives. Before relying on a previous result, [record the inputs and check what has changed](./docs/maintenance_en.md).

| Goal | Guide |
| --- | --- |
| Inspect facts, command sources and setup gaps | [Discovery and Doctor](./docs/adoption_en.md) |
| Share instructions across Codex, Claude Code, Cursor and GitHub Copilot | [Preview pointers and test your client](./docs/tools_en.md) |
| Inspect file scope, archive or restore corrections | [Context and memory](./docs/maintenance_en.md) |
| Merge newer protocols with local edits | [Upgrade, conflicts and rollback](./docs/upgrade_en.md) |
| Choose optional integrations | [Catalog and licenses](./references/recommended-integrations_en.md) |

## Motivation and purpose

Every developer builds a personal workbench. The tools and projects are naturally diverse. This project-level foundation takes the form of a project-level collaboration layer. It preserves facts and corrections, manages adopted capabilities and their risk boundaries, and keeps evidence alongside the project. The goal is a minimal common foundation that makes collaboration seamless across tools and sessions.

A single product can share a parent layer while each repository keeps its own rules and history. Initialization creates eight core files and updates ignore rules. Even `--force` preserves project data, routes and logs. Preview `upgrade` first for customized protocol files.

<details>
<summary>Optional capabilities and verification limits</summary>

The catalog in `references/recommended-integrations.json` lists one recommendation per source repository. Skill and MCP Server recommendations are never installed or enabled automatically. Review source, license and path first. Project-level defaults are `.agents/skills` and `.codex/config.toml`.

```sh
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

The validator compares installed skills and managed configuration against the manifest and lock. Secret detection uses heuristics. Verify permissions, client behavior, live status and product acceptance independently.

</details>

[Contributing and feedback](./CONTRIBUTING_en.md)

## Community

AI Project OS is shared with the open-source community on [LINUX DO](https://linux.do).

## Star History

<a href="https://www.star-history.com/?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&theme=dark&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
  </picture>
</a>

## License

Apache-2.0
