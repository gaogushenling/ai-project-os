# Inspect context and maintain memory

[中文](./maintenance.md) | **English** | [日本語](./maintenance_ja.md) | [Русский](./maintenance_ru.md) · [Getting started](./getting-started_en.md)

Run these commands from the kit with Python 3.11 or later. Replace `PROJECT` with the collaboration root. The reports work offline. Avoid putting sensitive information in task descriptions or IDs.

## Record a check and compare the files when you resume

Suppose `APP-1` covers cart totals. Run `python -B test_cart.py` separately in the project directory, then return to the kit root to record the outcome. This example assumes the check passed. Substitute your actual command, files and result.

```sh
python scripts/aios.py handoff --target PROJECT --task APP-1 --summary "Cart totals checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --next "Review discounts"
python scripts/aios.py resume --target PROJECT --task APP-1 --limit 3
python scripts/aios.py resume --target PROJECT --task APP-1 --require-current
```

`handoff` appends one entry to today's `YYYY-MM-DD.md` in the existing `docs/ai/logs/` directory. Supply a stable ID with `--task`, a short update with `--summary`, the command or description with `--check` and one of `passed`, `failed` or `pending` with `--result`. Optionally name the next step or owner with `--next`. **The tool records your report without running `--check`.** Exit code `0` means it wrote the entry, even for a reported failure. Invalid arguments, unreadable inputs or a failed log write produce code `2`. Keep each field on one line. Omit credentials, URLs and absolute paths. The whole entry is limited to 8192 bytes.

Repeat `--file` for the implementation, tests and configuration that affect the check. List 1 to 32 regular files relative to the collaboration root, up to 32 MiB each. Avoid links, private files and handoff logs. `evidence.files` maps paths to SHA-256 digests of the raw bytes. The root repository's `HEAD` is recorded in `revision` when available for reference. Unrelated commits have no effect on the comparison. Even a line-ending change in a listed file counts. Check unlisted dependencies, the runtime environment and product acceptance separately.

`resume` matches the exact case-sensitive ID and returns up to three entries by default, newest date first and latest line first within a day. An ordinary query can succeed with an empty array. `--require-current` tests only the newest entry and prints JSON for both `0` and `1`.

| Exit code | What to do |
| --- | --- |
| `0` | The latest report says `passed` and `evidence.status` is `unchanged`. Confirm the current scope and applicable gates. |
| `1` | The latest entry is missing, uses the old format, lacks a passing result or cannot establish a match. For `changed`, inspect modified or deleted paths in `changed_files`. For `unavailable`, check for unreadable inputs, damaged entries or future dates. Rerun affected checks and append a new entry. |
| `2` | Check the arguments and log paths. Make sure the logs can be read safely. |

Keep existing `- [handoff:APP-1] ...` lines intact. Confirm the task is still open. If work should continue, rerun the check and append a `handoff` with the same ID. A historical summary alone cannot establish a current pass.

## Review files referenced by memory

Optionally add `file_sha256` to an active entry in `docs/ai/memory.json`. Keep the entry's other fields. Map each relative path to a 64-digit hexadecimal digest. This fragment shows just the added field. Replace the sample value with the actual digest from `evidence.files` at the time of a passing check.

```json
{
  "file_sha256": {
    "cart.py": "05b8a309e1af5915745ae402758b35ea4c30d8d5e8a78b178a4fb296877476ab"
  }
}
```

```sh
python scripts/aios.py memory --target PROJECT --review --format json
```

`--review` is read-only. Start with `review_ids` and `suggestions`. Here `changed_files` and `invalid_references` list **memory IDs**. The former flags changed content, the latter a problem with the path, readability or digest format. Fix broken references first. Update evidence, `verified_at` and digests only after the check passes again. Entries without this map still get expiry and conflict checks. For `promote_correction`, confirm a shared cause across separate cases before adding a regression test or proposing a narrowly scoped rule for review.

## Read in batches and retain all gates

```sh
python scripts/aios.py context --target PROJECT --route resume --route verify --budget 4000 --format json
```

`--budget` sets the estimated token allowance per batch. Follow `budget.batches` in route order. `fits` means one batch, `split` means several and `oversize` means an individual file exceeds the limit. Read each file in `budget.oversize` in sections before acting. Batching preserves all files, gates and confirmation requirements.

## Generate a local diagnostic report

```sh
python scripts/aios.py doctor --target PROJECT --deep --task APP-1 --budget 4000 --html report.html
```

The report covers adoption, the latest handoff for the exact ID, memory review, context budget and tool suggestions. `report.html` is relative to the current working directory. Choose an unused filename in a writable directory. Existing files are never overwritten. Append `--lang zh`, `--lang en`, `--lang ja` or `--lang ru` to choose the HTML language. The HTML report uses the project's record language when available, falling back to Chinese. This option affects only HTML. Terminal suggestions remain in English.

The `doctor` exit code reflects adoption. `0` means `ready`, `1` means `partial` and `2` signals invalid arguments or a failure to create the report. A ready project can still need a new check. Use `resume --require-current` above to test the handoff in automation.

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
