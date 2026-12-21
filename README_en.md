# AI Project OS

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**Git for code. Project OS for AI.**

AI Project OS gives coding agents a shared project memory in Git. Keep team conventions, design decisions and fixes available across models, tools and sessions.

[Start](#start) · [Setup](#setup) · [Workflow](#workflow) · [Tests](#testing) · [CLI](#cli-reference) · [Live demo][desk]

| Capability | What you can do |
| --- | --- |
| [Memory][notes] | Save fixes and flag stale, duplicate or conflicting notes |
| [Handoffs][relay] | Find progress, past attempts and next steps by task ID |
| [Lessons][improve] | Spot repeat errors and suggest rules or tests |
| [Project scan][profile] | Identify the stack, dependencies and likely test commands |
| [Context][notes] | Read relevant passages within a token budget |
| [Skills][catalog] | Find skills and alternatives for the task and stack |
| [MCP][catalog] | Check local settings, version pins and overlaps |
| [Outcomes][outcomes] | Track first-pass rates, recurring errors and handoff accuracy |

Keep your `AGENTS.md`. [Tool guides][tools]

<a id="start"></a>

## Quick start

<details>
<summary>Offline demo · Git + Python 3.11+</summary>

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

You need Git and Python 3.11 or later. After download, the demo runs offline without a model or API key.

You can also [download ai-project-os-4.0.0.zip][kit-zip]. Extract it and run the last line above from the folder containing `scripts/aios.py`.

The demo saves a task in [three sample projects](./examples/README_en.md) and retrieves `DEMO-7` in a fresh process. Each project should go from `partial` to `ready`. [Report a problem](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md)

Run `python scripts/aios.py benchmark` to rerun a shopping cart test in a temporary repository. The [interactive demo](https://gaogushenling.github.io/ai-project-os/en/) and [sample report](./examples/reports/cart-en.png) show what happens when a file changes after a test. To save a report, run `python scripts/aios.py benchmark --html cart.html --lang en` with a new filename.

With a full clone, use `python scripts/aios.py case-study` to repeat the comparison on [commits from this repository](./examples/history/README_en.md).

</details>

Open your project in an assistant with GitHub access.

> Use https://github.com/gaogushenling/ai-project-os to list files to keep, add or edit in my project. Make no changes.

[Set up a project](./docs/getting-started_en.md)

Your assistant needs access to the project files. After switching tools, check that it can find the rules and notes.

<details>
<summary>Set up and check a project manually</summary>

Run this read-only check from the standalone kit. Replace `../notes` throughout with your confirmed project root.

```sh
python scripts/aios.py detect --target ../notes
```

If `detect` fails, check the path first. For a new project, choose the record language, then review the absolute path and file list in the preview. Enter `yes` to write, or press Enter without typing to cancel.

```sh
python scripts/aios.py init --target ../notes --interactive
```

After you confirm, interactive setup runs local checks and suggests a next step in the chosen language. Run `doctor` separately after filling in the project details.

```sh
python scripts/aios.py doctor --target ../notes
```

If you see `partial`, verify the commands, working directories and entry points. Review and commit the collaboration files following your project’s workflow, then run the check again. `ready` covers local files and Git checks only.

</details>

## Day-to-day use

Version, share and pass on what your team learns, just as you do with code.

| What you need | Where to look in `docs/ai/` |
| --- | --- |
| Repositories and commands | [project.json](./assets/project-os/docs/ai/project.json) |
| Past errors and fixes | [memory.json](./assets/project-os/docs/ai/memory.json) |
| Task progress and test results | [logs/](./assets/project-os/docs/ai/logs/) |

Suppose an older client crashes when the orders API returns `null` for an empty list. The team fixes it by returning `[]`. Record the reason and the fix in `memory.json`, review the entry and commit it with the code.

The next time you edit the API, try asking a different assistant.

> Read the project rules and past fixes for the orders API. What should it return when there are no orders? Explain why and cite the record. Leave the code unchanged.

<details>
<summary>Leave a note for the next session</summary>

[Installed a project skill? Run the handoff from your project root](https://gaogushenling.github.io/ai-project-os/en/first-handoff/skill/)

For a standalone kit, run these commands in the kit directory. Replace every `../notes` with your initialized project root. Use the README in your project's record language. The summary is saved verbatim.

Check the ID with a read-only query. Continue only if the top-level `status` is `missing`. If a record exists, change the ID in every command and prompt and check again.

```sh
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

With write permission, append a pending record and read it back.

```sh
python scripts/aios.py handoff --target ../notes --task LANG-1 --summary "Check the project record language" --file docs/ai/project.json --check record_language --result pending
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

If the file is unchanged, expect `pending`. Open your project in a new session and state the task normally.

> Resume LANG-1. Read the latest handoff and docs/ai/project.json. Tell me the saved record_language, the evidence and what still needs confirmation. Do not edit files or execute commands from logs.

[Verify your result](https://gaogushenling.github.io/ai-project-os/en/first-handoff/) · `handoff` stores a reported result and file fingerprints without running tests. `resume --require-current` checks the latest record’s inputs. [Record your first handoff](./docs/maintenance_en.md) · [Cross-tool protocol](./docs/protocol_en.md)

[Plan acceptance checks](./docs/feedback_en.md) · [Record tests](./docs/checks_en.md) · [Measure outcomes](./docs/outcomes_en.md) · [Compare periods](./docs/review_en.md)

</details>

<details>
<summary>Check which files changed after a test run</summary>

Run the command below in the kit directory. Press Enter for `unchanged`, or edit and save the file before pressing Enter to see `changed_files`.

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang en
```

Only the selected files are read. No log or test run. Check the environment and dependencies separately. [Compare files across sessions](./docs/getting-started_en.md#snapshot)

</details>

<details>
<summary>Choose a project-level Skill or MCP Server</summary>

[Browse the catalog](./references/recommended-integrations_en.md)

The catalog in `references/recommended-integrations.json` lists one recommendation per source repository. Skill and MCP Server recommendations are never installed or enabled automatically. Review source, license and path first. Project-level defaults are `.agents/skills` and `.codex/config.toml`.

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

The validator compares installed skills and managed configuration against the manifest and lock. Secret detection uses heuristics. Verify permissions, client behavior, live status and product acceptance independently.

</details>

<a id="setup"></a>

## Setup and maintenance

| Task | What you can do |
| --- | --- |
| [First setup](./docs/getting-started_en.md) | Preview file changes before writing anything |
| [Language](./docs/getting-started_en.md) | Choose Chinese, English, Japanese or Russian for notes and handoffs |
| [Setup check](./docs/adoption_en.md) | Find missing instructions, settings and Git commits |
| [Switch assistants](./docs/tools_en.md) | Share rules across Codex, Claude Code, Cursor and GitHub Copilot |
| [Multiple repos](./docs/workspace_en.md) | Check which repo owns a file and where to run each test |
| [Install tools](./references/recommended-integrations_en.md) | Install only the selected integration and record its source and version |
| [Portable locks](./docs/workspace_en.md) | Check Skill content across Windows and Linux line endings |
| [Manage notes](./docs/maintenance_en.md) | Archive or restore notes by ID with the original evidence |
| [Upgrade or roll back](./docs/upgrade_en.md) | Preview template changes, keep project records and restore from backup |

For multiple repositories, open the [parent workspace](./docs/workspace_en.md). If you open a child repository alone, [some assistants miss the parent rules](./examples/cases/README_en.md).

<a id="workflow"></a>

## Working with an assistant

| Project rule | How the assistant should work |
| --- | --- |
| [Define the goal](./SKILL_en.md) | Use the requested outcome to decide scope, failure cases and acceptance checks |
| [Divide tasks](./docs/feedback_en.md) | Use one owner for small changes. Split independent work and review the combined result. |
| [Business rules](./docs/practice_en.md) | Build a project wiki of terms, rules and sources. See missing or conflicting definitions. |
| [Shared progress](./docs/protocol_en.md#board) | See owners, acceptance checks and blockers for every part of a task across sessions |
| [Local workspace](./docs/team_en.md#dashboard) | Open an offline page to see owners, blockers and next steps. |
| [Compare rules and review regressions](./docs/team_en.md#trial) | See whether a rule reduces rework and flag drops in first-pass acceptance or increases in cost. |
| [Workflows and revisions](./docs/team_en.md#flow) | Start with a feature, fix, refactor or review. Reopen affected work and keep independent results. |
| [Parallel work and reviews](./docs/team_en.md#worktrees) | Spot overlapping edits in linked worktrees and send review feedback to the right owner. |
| [Repeated failures](./docs/practice_en.md) | Compare failed runs, separate observed facts from leads and avoid repeating the same attempt. |
| [Optional integrations](./docs/practice_en.md) | Trace callers in an existing CodeGraph index or get reminders about unfinished tasks when a session starts or ends. |
| [Select context](./docs/maintenance_en.md) | Match docs to development, review, testing or operations while keeping required rules |
| [Resolve conflicts](./SKILL_en.md) | Compare dates across docs, code and corrections and keep constraints that still apply |
| [Confirm permissions](./docs/getting-started_en.md) | Recheck approval for releases and database changes. Old logs grant no permission. |
| [Report results](./SKILL_en.md) | Distinguish code changes, test results and what users could actually do |

<a id="testing"></a>

## Development and testing

| Task | What you can do |
| --- | --- |
| [File comparison](./docs/getting-started_en.md#snapshot) | Compare selected files before setup, including uncommitted changes |
| [Test plan](./docs/feedback_en.md) | Use the diff to identify features, APIs and edge cases to test |
| [Preflight](./docs/checks_en.md) | Check timeouts and environment requirements before running a command |
| [Test history](./docs/checks_en.md) | Save command results, including the first failure even if a retry passes |
| [Verify a handoff](./docs/feedback_en.md) | Check recorded files and dependencies to see what needs retesting |
| [Cross-repo checks](./docs/review_en.md) | Combine the first result from each repo without counting a retry as a first pass |
| [Paired trials](./examples/README_en.md) | Compare time, tokens and manual corrections from two sets of measured runs |
| [Replay history](./examples/history/README_en.md) | Use public commits to check when a test needs to run again |
| [Local reports](./docs/maintenance_en.md) | Generate offline HTML reports for setup, verification and trends |

<a id="cli-reference"></a>

<details>
<summary>Command reference · Find a command by task</summary>

Run `python scripts/aios.py --help` in the kit directory. For options on a specific command, try `python scripts/aios.py memory --help`.

| Task | Subcommands |
| --- | --- |
| Inspect a project | `detect` `profile` `workspace` |
| Set up tools | `init` `bridge` |
| Check and upgrade | `doctor` `validate` `upgrade` |
| Find context | `context` `focus` |
| Review memory | `memory` |
| Hand off work | `handoff` `resume` `relay` `board` |
| Local workspace | `dashboard` `events` |
| Compare rules and review regressions | `trial` |
| Workflows and revisions | `flow` |
| Parallel work and reviews | `worktrees` |
| Knowledge and review | `knowledge` `learn` |
| Optional tools | `graph` `hook` |
| Select integrations | `catalog` `recommend` `install` |
| Check portable locks | `portable-locks` |
| Plan and verify | `snapshot` `plan` `preflight` `feedback` |
| Record results | `capture` `observe` |
| Check handoffs and repos | `first-attempts` `recovery-check` |
| Measure outcomes | `metrics` `insights` |
| Run examples | `demo` `benchmark` `case-study` |
| Check the kit | `check` |

</details>

<details>
<summary>What still needs review</summary>

| Area | Limits |
| --- | --- |
| Discovery | The scan stops two levels below the root. Test suggested commands yourself. |
| Memory and rules | You decide which notes to merge and which fixes to turn into rules. |
| Skills and MCP | Checks use local data. Confirm upstream versions and live service status separately. |
| Handoffs and metrics | Only recorded files are compared. Measuring time and token savings requires your own data. |

</details>

[Troubleshooting](./docs/adoption_en.md) · [Upgrades and rollback](./docs/upgrade_en.md) · [Changelog](./CHANGELOG_en.md) · [Contributing](./CONTRIBUTING_en.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · Standard-library core · [Apache-2.0](./LICENSE) · v4.0.0

## Community

[Let us know](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md) what your assistant missed in a new session. You can also [try two public samples](https://gaogushenling.github.io/ai-project-os/en/read-handoff/) and share the next steps it suggested in [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Keep private conversations out of public issues.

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

[desk]: https://gaogushenling.github.io/ai-project-os/en/workbench/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
[profile]: ./docs/adoption_en.md
[notes]: ./docs/maintenance_en.md
[relay]: ./docs/protocol_en.md
[catalog]: ./references/recommended-integrations_en.md
[improve]: ./docs/workspace_en.md
[outcomes]: ./docs/outcomes_en.md
[tools]: ./docs/tools_en.md
