# Inspect context and maintain memory

[中文](./maintenance.md) | **English** | [日本語](./maintenance_ja.md) | [Русский](./maintenance_ru.md) · [Getting started](./getting-started_en.md)

Run these commands from the kit with Python 3.11 or later. Replace `PROJECT` with the collaboration root. Both reports work offline. Avoid putting sensitive information in task descriptions or IDs.

## Check what a task would load

```sh
python scripts/aios.py context --target PROJECT --task "resume APP-1 and deploy" --format json
python scripts/aios.py context --target PROJECT --route resume --route verify --format json
```

The first command selects `resume` and `operate` with the default template. Check `requires_confirmation` before acting. The second explicitly combines the handoff and verification gates. Read the latest handoff separately with `python scripts/aios.py resume --target PROJECT --task APP-1`. Prior instructions in a log do not grant permission.

The planner reads `docs/ai/routes.json`. English signals use case-insensitive word matches and Chinese signals use substrings. A numbered request to continue also matches an existing resume route. The planner favors gated actions over generic descriptions, keeps matching confirmation requirements and retains action gates on resume. Unmatched tasks use `default`. This is a keyword heuristic. Review ambiguous wording and repeat `--route` for every applicable action when overriding it. Follow the project's current authorization rules even if the output has no gate.

The report lists the entry instructions, memory skill, routes, project index and selected files once per resolved path. It rejects missing files and paths outside the root. File sizes come from filesystem metadata. No file bodies or task text are printed. `estimated_tokens` rounds the total bytes divided by four up to the next integer. This rough estimate varies in accuracy by language, encoding and tokenizer. `telemetry` is null. Runtime reads, conversation history, tools, cache use, actual tokens, costs and savings are unmeasured.

## Review active memory

```sh
python scripts/aios.py memory --target PROJECT --format json
python scripts/aios.py memory --target PROJECT --task "build app" --as-of 2026-01-15 --format json
```

The review covers tool failures, corrections and regressions in `docs/ai/memory.json`. It reports IDs and suggestions without printing evidence or resolutions.

- `expired` lists entries whose expiry date precedes the review date. The default is today. Changing the date only changes the expiry comparison. Use a historical checkout for a historical review.
- `relevant` lists unexpired IDs with a matching trigger when a task is supplied. Review `without_triggers` separately. Verify evidence again whenever its inputs change.
- `duplicates` groups matching trigger sets and resolutions after whitespace normalization. Trigger case is ignored. `conflicts` flags differing resolutions with a shared trigger. Compare scope, owners, dates and original evidence before accepting any suggestion. Distinct rules can share a trigger.
- `merge_suggestions` are for human review. Preserve every applicable constraint and evidence reference when editing a surviving entry. Resolve ambiguous `duplicate_ids` before moving entries. The CLI never merges or prunes automatically.

## Archive or restore one ID

Use the exact ID from the report in place of `example-id`. Preview, review the evidence, then apply only the intended change. Check Git changes and validate the project afterwards.

```sh
python scripts/aios.py memory --target PROJECT --archive example-id
python scripts/aios.py memory --target PROJECT --archive example-id --apply
python scripts/aios.py validate --target PROJECT
```

To reverse that change, preview restoration first.

```sh
python scripts/aios.py memory --target PROJECT --restore example-id
python scripts/aios.py memory --target PROJECT --restore example-id --apply
python scripts/aios.py validate --target PROJECT
```

Preview output describes current memory and the proposed action. Applied output describes the resulting state. Archive saves the full entry, section and list position in `docs/ai/memory.archive.json` before updating active memory. Restoration keeps the backup, so `archived_ids` can include restored IDs. Review and version both files together. A restored expired record still needs re-verification.

Each file is replaced atomically. If interrupted between files, verify both copies before retrying. A checksum detects accidental archive changes. Use trusted Git history for provenance. A conflicting ID, altered backup, redirected path or concurrent writer blocks the operation. If `docs/ai/.memory-write.lock` remains after interruption, confirm no writer is running and inspect both files before removing only that stale lock.

The standalone entry points `scripts/context.py` and `scripts/memory.py` accept the same arguments as the corresponding subcommands.
