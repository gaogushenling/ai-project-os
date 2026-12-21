# Team collaboration

[中文](./team.md) | **English** | [日本語](./team_ja.md) | [Русский](./team_ru.md)

<a id="worktrees"></a>

## Parallel work and reviews

Increase `--attempt` on each new round. Use `--owner` with `--event claim`, `delegate` or `takeover`. Repeat the owner and number on the result without an event. Older rounds stay in history. Upgrade all readers before numbering rounds.

Use `--result pending` with `needs_input`, `needs_approval`, `paused` or `interrupted`. Check `board` for outstanding requests. Send failed reviews to an upstream task with `--return-to`. Review the fix again without reopening unrelated work. Include `--review-file` in `--file`. Lines start at 1. Relocate comments if the digest changes.

The first command only reads Git. Adapt the CSV example below it to actual inputs and results. Shared paths warrant inspection. No command merges branches, runs logged text or grants permission.

```sh
python scripts/aios.py worktrees --target ../project --format markdown
python scripts/aios.py handoff --target ../project --task EXPORT-1-review --attempt 2 --summary "Filter missing" --check "Downloaded CSV matches the filtered list" --result failed --return-to EXPORT-1-api --file api/export.py --file web/export.tsx --review-file api/export.py --line 1
python scripts/aios.py board --target ../project --plan examples/board.json --format markdown
```

<a id="flow"></a>

## Workflows and revisions

Print a `feature`, `bugfix`, `refactor` or `review` template. Save the output as UTF-8 JSON and replace the task IDs, owners, files, deliverables and acceptance checks. The second command reads a sample plan.

Each item in `stages` describes a role and its allowed Skills and MCP tools. The list grants no permissions and installs nothing. Set `paused` to `true` to hold that stage and its dependents. For human review, inspect the result and copy its JSON `review_key` into `reviewed` as `{"by":"reviewer","key":"actual digest"}`. Check again when upstream reports, inputs or measured evidence change. A review records a decision. Release permissions remain with the project.

Use `--require-verified` for local measurements. Repositories using custom Git filters or submodules need separate inspection to avoid launching other programs.

Measured task IDs must match `[A-Za-z0-9][A-Za-z0-9._-]{0,79}`

```sh
python scripts/aios.py flow --template bugfix
python scripts/aios.py flow --input examples/flow.json --target ../project --format markdown
```

<a id="trial"></a>

## Compare rules and review regressions

Try the example first. Copy a proposal from `learn` into `proposal` and specify both rule versions and their SHA-256 digests. Pair independent receipts for the same task and input. Record first-pass acceptance, rework and available meters. Keep `replay`, `observed` and `watch` separate. Missing measurements stay outside their denominators. Keep `demo` true for examples and use false only for real data.

An improvement across at least three observed pairs can suggest a limited trial. A pass turning into a failure, higher total rework or more than 20% growth in comparable time, tokens, tool calls or cost triggers a warning. A regression during rollout suggests rollback. Check provenance and representativeness before deciding.

To compare retry limits, leave `pairs` empty, include `retry_replay` below and pass `--target ../project`. Supply a local historical check digest in `evidence` and an independently labelled `expected_pause`. The report counts false and missed pauses separately. No candidate code runs.

```json
{"retry_replay":{"baseline_limit":3,"candidate_limit":2,"cases":[{"evidence":"<sha256>","expected_pause":false}]}}
```

```sh
python scripts/aios.py trial --input examples/trial.json --format markdown
```
