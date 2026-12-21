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
