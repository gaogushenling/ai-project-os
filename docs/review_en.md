# Reviewing outcomes over time

[中文](./review.md) | **English** | [日本語](./review_ja.md) | [Русский](./review_ru.md)

Choose one observed problem, add a check that would catch it, and compare the next period with the same measurement rules.

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang en
```

Open `outcomes.html`. In the demo, first-pass acceptance and recovery improved while a failure recurred. Add a regression check for that failure first. The minimum of one is for this tiny example only.

## Import repository verdicts

Save independent checks as a UTF-8 JSON array in `checks.json`. Use timezone-aware timestamps and the SHA-256 of each original receipt. Here two repositories contribute first verdicts for one task. One reused attempt 1 after a fix.

```json
[
  {"task":"CART-7","repo":"api","at":"2026-02-01T01:00:00Z","attempt":1,"result":"failed","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
  {"task":"CART-7","repo":"web","at":"2026-02-01T02:00:00Z","attempt":1,"result":"passed","evidence":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
  {"task":"CART-7","repo":"api","at":"2026-02-01T03:00:00Z","attempt":1,"result":"passed","evidence":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}
]
```

```sh
python scripts/aios.py first-attempts --kind demo < checks.json
python scripts/aios.py first-attempts --kind demo --jsonl < checks.json | python scripts/aios.py metrics --stdin --kind demo
```

Expect one failed task. Take the earliest formal verdict per repository. Any failure fails the task, all must pass to pass, otherwise it stays pending. Only represented repositories count. Incomplete fields, conflicting timestamps or missing first attempts exclude a task. Review `counts`, especially `restarted_attempts` and `excluded_tasks`. `--jsonl` writes eligible observations to stdout.

## Verify one handoff

Establish the expected state from independent evidence before the receiving session reads the current files. The example assumes a still-valid report. Use an unused opaque `--event` ID.

```sh
python scripts/aios.py recovery-check --target PROJECT --task CART-7 --route verify --expect current --event run-042
```

Preview uses replay mode. For a live handoff use `--kind observed`, then add `--apply` to record it. A mismatch is recorded too and exits 1. Invalid requests or blocked writes exit 2. A match does not grant permission.

## Decide whether a change is meaningful

Use the [local journal](./outcomes_en.md) to compare adjacent periods of equal length. Each cohort ends on its latest observation unless you supply `--until YYYY-MM-DD`. Timestamps convert to UTC. Use UTC days for manual events. Existing 1.4 journals remain readable. A task ID and its derived `task-` plus 64 lowercase hex digits are treated as one identity. Reserve this format for generated keys.

```sh
python scripts/aios.py insights --target PROJECT --days 14
python scripts/aios.py insights --target PROJECT --minimum 10 --min-first-pass 0.8 --max-repeat-error 0.2 --min-recovery 0.9
```

When either denominator is below `--minimum`, counts remain visible without a trend. Optional limits use exact current fractions. Below-target results or insufficient evidence exit 1 when a limit is requested. Example targets are illustrative. Unknown costs remain unknown. Compare like tasks, coverage and meters. Recommendations do not change code or policy or authorize releases.

Use `--review-ids` only in a trusted terminal. JSON adds up to ten recurring error families, recent first failures and recovery mismatches per list. Trace event IDs and evidence hashes to original receipts. HTML remains aggregate only.
