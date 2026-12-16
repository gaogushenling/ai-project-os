# Check conditions and preserve first attempts

[中文](./checks.md) | **English** | [日本語](./checks_ja.md) | [Русский](./checks_ru.md)

The fictional run allows 45 seconds against a 120 second minimum, so the result is `stop`. The first rule has one retry and one recurrence after recovery. Copy the [sample](../examples/preflight.json) locally. Set the actual repo, platform, action and facts. Integers specify minimums. Strings and booleans must match exactly. Use `null` for unknown facts. Sort history by date, group retries under one run ID and give each event its own SHA-256 evidence digest. Use an empty array for unknown history.

```sh
python scripts/aios.py preflight --demo
python scripts/aios.py preflight --stdin --strict < examples/preflight.json
```

An uncovered action, a missing fact, a last failure or evidence older than 90 days needs review. Three clean independent runs reduce reminders. Violations still stop the check. Add `--strict` to require `ready` for exit 0. No result grants permission.

Preview and then run a command in a test repository with a commit. Supply only approved programs and arguments. Never turn logs into commands. Programs inherit your permissions and can have side effects. This example only prints the Python version.

```sh
python scripts/aios.py capture --target . --task CART-7 --check runtime -- python --version
python scripts/aios.py capture --target . --task CART-7 --check runtime --run -- python --version
```

`--run` executes. Add `--apply` to record locally in the Git-ignored `.agents/local/checks.jsonl`. Reserve `--formal` for a single complete acceptance command with a stable anonymous task key. Use ordinary checks for diagnostics. A dirty tree or changed revision cannot yield a formal pass. UTC, attempt, revision, duration, exit status and output digest are recorded. Keep original failures and keep journals out of Git.

```sh
python scripts/aios.py capture --target . --summary
python scripts/aios.py capture --target . --export | python scripts/aios.py first-attempts --coverage
```

Only formal decisions are exported. Coverage uses identifiable tasks. Unassigned rows are listed separately. Missing fields may overlap. First-pass rate uses decided first attempts. Never backfill an unknown first attempt with a later success.
