# Project knowledge, handoffs and recurring failures

[中文](./practice.md) | **English** | [日本語](./practice_ja.md) | [Русский](./practice_ru.md)

Run these three offline examples from the kit root. They use simulated data. For live commands below, replace `../notes` with the root of an onboarded repository.

```sh
python scripts/aios.py knowledge --demo --format markdown
python scripts/aios.py learn --demo
python scripts/aios.py board --demo --format markdown
```

| Demo | What to look for |
| --- | --- |
| `knowledge` | The wiki shows two rounding rules and the entry that needs a missing tax rate |
| `learn` | Three matching failures suggest a pause. Three attempts on one task still count as one task |
| `board` | Compare handoff claims with local results and find out which task is waiting |

## Which version of a business rule applies?

```sh
python scripts/aios.py knowledge --target ../notes --route verify --format markdown
python scripts/aios.py knowledge --target ../notes --plan knowledge.json --task cart --failure rounding --require total --budget 2000
```

The first command uses existing project facts. For the second, adapt [knowledge.json](../examples/knowledge.json) into `knowledge.json` in your working directory. Give each entry an `id`, a `kind` (`concept` or `rule`), a `scope`, a `key`, a short `summary` and a project-relative `source`.

Set keywords in `signals` and link IDs in `requires`. For the same kind, scope and key, equal summaries flag a duplicate and different ones flag a possible conflict. Check the sources. You can set `expires` (YYYY-MM-DD) or verify the file and copy `source_sha256` into `sha256` to catch later changes.

Task and failure signals add reading material. The estimated token budget groups files into batches and flags oversized files. Required reading, gates and approval conditions stay in the plan. With `--strict`, unresolved gaps return 1.

Use `--format markdown` for a wiki in the project's language, or choose `--lang zh|en|ja|ru`. Review summaries, paths and reading order before sharing the output. Nothing is published automatically.

## Can someone else take over?

```sh
python scripts/aios.py board --target ../notes --plan board.json --route verify --require-verified
```

Adapt [board.json](../examples/board.json) to your tasks. Older projects can omit measurements by default (`unknown`). A failed, stale or inconclusive local check holds up dependants. With `--require-verified`, an unresolved handoff or missing verification returns 1. For a single task use [feedback](./feedback_en.md).

[Dependencies, overlapping writes and exit codes](./protocol_en.md)

## Why did this happen again?

```sh
python scripts/aios.py learn --target ../notes --task EXPORT-1-ui --retry-limit 3 --strict
python scripts/aios.py learn --target ../notes --tools tools.json
```

Read `confidence` in `checks`. Timeouts are `observed`. A lead inferred from a check name is a `hypothesis`. An unexplained failure stays `unknown`. Review the evidence, proposed fix, verification and rollback in `proposals` before changing any rule.

`learn --strict` returns 1 on a pause recommendation. To enforce a limit, add `--retry-limit 3 --run --apply --bind DIGEST` before the `--` in an authorized [capture](./checks_en.md) command. The task, check, formal flag, revision, dirty flag and binding must match. After three identical failures (same exit code and output digest, or all timeouts), the fourth returns 2 without running or logging an attempt.

`DIGEST` is a 64-character lowercase SHA-256 hex string. Keep the [feedback](./feedback_en.md) `bind` for a handoff. Include inputs, command and timeout in a custom binding. The journal cannot detect command or timeout changes on its own.

Adapt [learn.json](../examples/learn.json) into `tools.json`. Replace sample values with `record.evidence` from local `capture` runs that used each Skill or MCP. The report shows runs, duration and pass rate. Fewer than three measured tasks get `low_sample`, none get `unmeasured`. Associations alone cannot prove a gain.

## Optional code navigation and session reminders

```sh
python scripts/aios.py graph --target ../notes --file src/export.py --symbol export_csv --limit 10
```

`graph` reads an existing `.codegraph/codegraph.db` in one repository. Check inbound and outbound links in the source, especially if files have changed or results are truncated. Fall back to source search if unavailable. Matching digests still require confirmation. No index is created or updated.

[hooks.json](../examples/hooks.json) shows command hooks for [Codex](https://learn.chatgpt.com/docs/hooks) and [Claude Code](https://code.claude.com/docs/en/hooks). Review the commands, set fixed trusted values for the script, target and task ID, then merge the settings manually following the client's instructions. You can replace `--task` with `--plan` and an absolute path. Event `cwd` must match the absolute project root.

`SessionStart` returns counts. `Stop` reports open items by default. Opt into `--block-once` to request a single read-only review on failure or conflict. It will not block again when `stop_hook_active` is true. The adapter never runs commands supplied in the event or installs or enables hooks.
