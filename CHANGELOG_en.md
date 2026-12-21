# Release notes

[中文](./CHANGELOG.md) | **English** | [日本語](./CHANGELOG_ja.md) | [Русский](./CHANGELOG_ru.md)

## 4.0.0

2026-12-21

[Local workspace](./docs/team_en.md#dashboard) · Open an offline page to see owners, blockers and next steps.

## 3.9.0

2026-12-21

[Compare rules and review regressions](./docs/team_en.md#trial) · See whether a rule reduces rework and flag drops in first-pass acceptance or increases in cost.

## 3.8.0

2026-12-21

[Workflows and revisions](./docs/team_en.md#flow) · Start with a feature, fix, refactor or review. Reopen affected work and keep independent results.

## 3.7.0

2026-12-21

[Parallel work and reviews](./docs/team_en.md#worktrees) · Spot overlapping edits in linked worktrees and send review feedback to the right owner.

## 3.6.0

2026-12-18

| Question | Where to look |
| --- | --- |
| Which tasks are waiting? | `board` shows local check results alongside progress. A failed prerequisite holds up dependent tasks. |
| Why does a failure keep coming back? | `learn` groups failure signals and labels hypotheses and unknown causes. Each draft lists evidence, scope, a check and a rollback for human review. `capture --retry-limit` can stop repeated failures under the same conditions. |
| What does this term mean here? | `knowledge` selects reading material from a glossary and rule index using the task and failure clues. It flags missing or conflicting definitions, expired rules and changed sources, and can render a project wiki in Markdown. |
| How did runs using a tool go? | `learn --tools` summarizes measured runs explicitly linked to a Skill or MCP server. It marks missing data and small samples. Pass rates cannot establish causality. |
| Where do I pick up in another tool? | `graph` reads cross-file references from an existing CodeGraph index. `hook` can return handoff reminders for `SessionStart` and `Stop` events in compatible clients. |

[Examples and requirements](./docs/practice_en.md)

## 3.5.0

The UI can be ready while API integration is still pending. A shared table shows progress, owners and which reviews must wait. Single-task handoffs still work as before. [Try the board](./docs/protocol_en.md#board)

```sh
python scripts/aios.py board --demo --format markdown
```

## 3.4.0

Kit v3.4.0 keeps the 3.2.0 templates and Relay v1. If your project already uses those templates, update only the kit. Keep your project files and skip initialization and migration.

New read-only `snapshot` command. See which files changed in one terminal or compare a group of files across sessions without initialization or project logs. [Try your own files before setup](./docs/getting-started_en.md#snapshot)

## 3.3.0

Kit v3.3.0 keeps the 3.2.0 templates and Relay v1. If your project already uses those templates, update only the kit. Keep your project files and skip initialization and migration.

A tested ZIP and four localized feedback forms are available, even if you got stuck before the example ran. [Stuck?](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md)

Discovery and preview from an installed skill no longer create Python cache files in the project. Setup lists missing templates before writing anything.

From a child repository, try `detect --check-parents` or `doctor --check-parents` to locate a possible parent workspace. [What do Codex and Copilot see in a nested repo?](./examples/cases/README_en.md#client-discovery)

## 3.2.0

Interactive setup now checks the project after a confirmed write and suggests one next step in the record language. Existing rules, language and history stay intact. Git content filters trigger a manual review. Explore the four-language demo, a 25-second captioned replay, cross-client case studies and a short feedback form. [Case studies](./examples/cases/README_en.md)

## 3.1.0

Choose the language of project records once at setup. New logs, memory and handoffs follow that choice. Chinese is the default. Existing settings and records are preserved. [English](./docs/getting-started_en.md)

## 3.0.1

See each run separately from reusable evidence. Feedback probes only the repositories on the ownership paths of handoff inputs. Full workspace checks remain available. [Verification report](./docs/feedback_en.md)

## 3.0.0

2.4 assigns effort by risk. 2.5 proposes boundary, UI, contract and rollback checks. 2.6 rechecks handoffs and repository revisions. 3.0 binds actual results to the latest inputs and produces offline reports in four languages. [Plan checks and resume in a fresh session](./docs/feedback_en.md)

## 2.3.0

2.1 checks preconditions. 2.2 records command outcomes and missing acceptance fields. 2.3 distinguishes retries, recurrence and sustained recovery. [Check conditions and preserve first attempts](./docs/checks_en.md)

## 2.0.0

- Aggregate first verdicts across repositories, verify handoff decisions and compare adjacent periods. Handles restarted counters, duplicate aliases and UTC boundaries. [Review two periods of evidence](./docs/review_en.md)
- Relay v1 and observation v1 remain compatible. Upgrade and roll back from 1.3 or 1.4.

## 1.4.0

- Track first-pass acceptance, repeated failures, recovery decisions and usage. Observations, replays and demos stay separate. [Measure real task outcomes](./docs/outcomes_en.md)
- `observe` · `metrics --demo` · `metrics --stdin`

## 1.3.0

- Check repository ownership, locate relevant passages and optionally count tokens locally. [Working across repositories](./docs/workspace_en.md)
- Adopt existing entries, migrate Skill locks across line endings and check handoff readiness. Memory review separates recurring failures, potential conflicts and shared triggers.
- `ai-project-os/relay/v1` · `Python 3.11+`

## 1.0.0

- The [v1 handoff protocol](./docs/protocol_en.md) includes a JSON Schema and a separate reader. `relay` checks local gates, the task and inputs. `handoff` can record decisions and previous attempts.
- `profile` maps candidate dependencies and local capabilities. `case-study` tests reuse across [four public commits](./examples/history/README_en.md).
- [Preview changes, upgrade or roll back](./docs/upgrade_en.md) from 0.3.0, 0.2.0 or be6078b.

## 0.3.0

- `handoff` records the user-reported check result and SHA-256 fingerprints of selected files. It never runs the check. `resume --require-current --task CART-7` succeeds only if the latest handoff for that task reports a pass and every selected file still matches. Verify acceptance separately.
- `doctor --deep` adds offline diagnostics. For an optional local HTML report, use `doctor --deep --html report.html`.
- `recommend` uses local project evidence, the task and existing capabilities to suggest tools without installing or enabling them. The [updated catalog](./references/recommended-integrations_en.md) revises the Sentry, Microsoft and AWS skill sources and explains when to choose Playwright CLI, Playwright MCP or Chrome DevTools MCP.
- `memory --review` flags expired records, changed files, invalid references and possible conflicts. For recurring corrections, it suggests when to add a regression test or propose a project rule for human review. Records and rules stay intact.
- `context --budget 4000 --route default` groups whole files in reading order using an estimated token budget. It flags oversized files and retains all required reading and checks.
- `init --interactive` previews the plan and writes only after explicit confirmation. Press Enter to cancel.
- `benchmark` replays a synthetic shopping cart regression offline in a temporary repository. It compares how often a past pass is reused incorrectly with and without file fingerprint checks. `benchmark --pairs pairs.json` summarizes paired observations you provide. The synthetic example runs no model and cannot establish time or token savings.
- [Upgrading to `0.3.0`](./docs/upgrade_en.md) recognizes `0.2.0` markers and still supports `be6078b`. Preview the changes, review local customizations and keep the rollback ID after applying.

## 0.2.0

Try `python scripts/aios.py demo` in a fresh checkout with Git and Python 3.11+. No dependencies to install. The original script entry points remain available.

- [Discover and verify](./docs/adoption_en.md) project evidence, entry links, ownership and committed records. Start with `detect` and `doctor`.
- [Share one layer](./docs/tools_en.md) through opt-in pointers for Codex, Claude Code, Cursor and GitHub Copilot. Existing instructions are preserved.
- [Inspect context and memory](./docs/maintenance_en.md) by task. Review stale, duplicate and potentially conflicting records. Preview archival or restore by exact ID.
- Hand work off with an acceptance check and evidence. Small tasks can stay with one owner. Larger tasks retain independent checks and a single integrator.
- [Preview an upgrade](./docs/upgrade_en.md) from `be6078b`. Review changes to both protocol files and keep a local recovery ID. State and custom routes stay in the project.

### Compatibility

The data schema stays at version 1. Projects with an unknown protocol baseline need manual comparison. Client-specific loading requires verification in that client. The [offline examples](./examples/README_en.md) exercise local setup without claiming model performance.
