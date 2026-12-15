# Measuring task outcomes

[中文](./outcomes.md) | **English** | [日本語](./outcomes_ja.md) | [Русский](./outcomes_ru.md)

Track first-pass acceptance, repeated failures, recovery decisions and usage. Observations, replays and demos stay separate.

Run the demo from the kit. One of four records is pending. Of the two tasks with decided first attempts, one passed. One of three failures recurred and three of four recovery decisions matched.

```sh
python scripts/aios.py metrics --demo
```

## Record evidence

Save the synthetic line below in UTF-8 as `event.jsonl`. Replace the example digest with the SHA-256 of a trusted check or receipt. Validation covers structure and duplicate IDs. Verify the source yourself. Keep prompts, keys, paths and raw conversations out of the journal.

```json
{"v":1,"id":"sample-1","task":"A","date":"2026-01-01","kind":"demo","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","acceptance":{"attempt":1,"result":"failed"},"failures":["format"],"resume":{"expected":"stale","actual":"current"},"usage":{"source":"client","id":"demo-1","tokens":100}}
```

Replace `PROJECT` with the collaboration root. The first command previews the record. The second requires Git to ignore both files under `.agents/local/`. The last command reads stdin directly. Use a shell supporting `<` or in PowerShell try `Get-Content -Raw -Encoding utf8 event.jsonl | python scripts/aios.py metrics --stdin --kind demo`.

```sh
python scripts/aios.py observe --target PROJECT < event.jsonl
python scripts/aios.py observe --target PROJECT --apply < event.jsonl
python scripts/aios.py metrics --target PROJECT --kind demo
python scripts/aios.py metrics --stdin --kind demo < event.jsonl
```

## Read the denominators

The default cohort is `observed`. Select `replay` or `demo` separately. Use a unique `id` per event and one `task` across retries. Events are ordered by `date` then input order. `--since` and `--until` are inclusive.

First-pass acceptance counts only decided first attempts (`attempt=1`). A successful retry cannot rewrite a failure. Missing first attempts and pending verdicts are separate.

The repeat rate divides recurring incidents by all recorded incidents. Prior occurrences in the same cohort count even before the date window. `failures: []` means checked and clear. An absent field means unknown.

Recovery compares a pre-established `expected` verdict with the measured `actual` value. Use an independent receipt or oracle. Never derive both fields from the same output.

Usage stays separate by `provider`, `client` and `goal`. Meter IDs are globally unique. When available, record billed cost in millionths of a currency unit with both `cost_micros` and `currency`. Never combine sources or currencies or infer charges from tokens.

A missing denominator yields `null`. Aggregates contain counts and digests. `window_sha256` covers the selected rows. `history_sha256` also includes earlier records used to identify repeats. The default journal `.agents/local/observations.jsonl` stays local. Keep original evidence separately. Stop writers and review a backup before correcting a record.

If `.agents/local/observations.jsonl.lock` remains, stop writers and inspect and back up its contents before moving it aside. Limits are 8 KiB per record and 32 MiB per ledger.
