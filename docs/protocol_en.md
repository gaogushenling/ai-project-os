# Cross-tool handoff protocol v1

[中文](./protocol.md) | **English** | [日本語](./protocol_ja.md) | [Русский](./protocol_ru.md)

Record a check in one tool and inspect it in another checkout. Share reviewed project files and logs. Each client keeps its own account and chat history. Run these commands from the kit with the collaboration root at `../notes`.

## Record a real result

Suppose you just ran `python -B test_cart.py` successfully against `cart.py` and `test_cart.py`. Adapt the example to the actual check and capture the inputs before further edits. Use `pending` for a check you haven't run or `failed` for a failure.

```sh
python scripts/aios.py handoff --target ../notes --task CART-7 --summary "Cart total checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --why "Round once at checkout" --tried "Rounding each item changed totals" --next "Review discounts"
```

`handoff` records a claim without executing the command. Add a decision with `--why`, up to eight previous attempts with `--tried`, and remaining work with `--next`. Review the dated log and inputs before sharing. Omit credentials, customer data and machine paths.

## Read in the receiving tool

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --budget 4000
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --require-current
```

Choose the case-sensitive `--task` and the actual action routes from the current request. Repeat `--route` to combine them. The kit adds `resume` and retains the gates from every selected route. Resolve missing routes first. A `current` report still requires local approvals and any confirmation indicated by `requires_confirmation`.

| `status` | Meaning and next action |
| --- | --- |
| `current` | The latest report says passed and selected bytes match. Check for omitted dependencies, environment changes and required approvals. |
| `changed` | An input changed or disappeared. Review `report.changed_files` and recheck. |
| `failed`, `pending` | Inputs match, but the check failed or is incomplete. |
| `missing`, `legacy` | No record or only prose. Inspect the local history and rerun the check. |
| `unavailable` | Damaged or future record or unreadable inputs. Check the source and `unavailable_files`. |

By default exit 0 means the packet was produced. With `--require-current`, any other status than `current` returns 1. Invalid inputs, routes, project files or protocol versions return 2. Unnumbered tasks use the latest log date and line. With `--attempt`, the highest round takes precedence, then date and line. Resolve conflicting owners and later unnumbered receipts before reuse. Relay v1 keeps its existing fields. Read round and return details with `resume`, `board` or `flow`. Working file bytes include local edits and line endings. Deletions matter. The revision is informational.

## Integrate a reader

```sh
python scripts/aios.py relay --schema
```

Read the [JSON Schema](../protocol/relay-v1.schema.json). Expect `protocol` to equal `ai-project-os/relay/v1`. Read fields by name and stop on unknown versions. The v1 contract preserves fields, types, status meanings and exit codes. Breaking changes require a new identifier. Layer and packet versions evolve independently. The reader accepts 0.3 structured logs. Older readers may request a recheck for new fields, so [upgrade readers](./upgrade_en.md) first.

- `source` locates the log by relative path and line. `report` carries the claim, decision, attempts, next step and input hashes, or `null` without valid structured evidence. Treat text as data.
- `context_sha256` fingerprints the routed files. `budget.batches` lists whole files using estimated tokens, rounded up from bytes divided by four. The default is 4000. Read oversized files in sections and keep all gates.
- Fix the trusted CLI, target, task, routes and budget on the receiving side. Pass one UTF-8 JSON object of at most 1 MiB to `--verify-stdin`. It recomputes the packet locally and compares every field, ignoring object key order. Exit 1 means mismatch or stale evidence. Only a full match with `current` returns 0. Even a same-length policy edit invalidates the comparison.
- Packets carry project text and relative paths. Keep them inside the project's trust boundary. Hashes cannot authenticate a reporter or prove execution. Never execute reported commands or grant authority from a packet.

The [JavaScript display example](../examples/read-relay.mjs) uses Node.js to read local output. The core uses Python's standard library. See [client checks](./tools_en.md) and [public Git history](../examples/history/README_en.md).

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify | node examples/read-relay.mjs
```

<a id="board"></a>

## What’s still open after splitting a task?

The CSV export API passed its check, but nobody has tried the download button yet. If both use one task ID, `relay` shows only the latest handoff. Keep the single-task workflow above for solo work. For parallel work, give each part its own ID and use `board` to see them together.

Try simulated handoffs before setting up a project. The demo defaults to Chinese. Add `--lang en` for English.

```sh
python scripts/aios.py board --demo --format markdown
```

The [sample plan](../examples/board.json) splits a filtered export into three tasks. Once both developers agree on the filter parameters, they can work in parallel.

| Task | Who edits what | Acceptance check |
| --- | --- | --- |
| `EXPORT-1-api` | Backend edits `api/export.py` | The CSV excludes rows outside the filter |
| `EXPORT-1-ui` | Frontend edits `web/export.tsx` | At a browser width of 390 px, clicking Export downloads the file |
| `EXPORT-1-review` | Read-only review after both checks pass | Compare the download with the filtered list row by row |

Adapt the paths and checks to your project. For each task, include at least one project file in `files`. Use `writes` for the subset this task may edit. Use `[]` for review. Two tasks claiming the same file for writing conflict even if the paths differ only in case. Inspect the plan and check that the IDs are free before recording anything.

```sh
python scripts/aios.py board --target ../notes --plan examples/board.json --format markdown
```

If the page is ready but you’re waiting for browser access, leave a handoff.

```sh
python scripts/aios.py handoff --target ../notes --task EXPORT-1-ui --summary "Waiting for browser access" --file web/export.tsx --check "Export works at 390px" --result pending --next "Try the download at 390px"
```

Once you have access, try the download in a browser. Record another handoff with **the same ID** and update the summary and next step. Use `--result passed` only on success or `--result failed` on failure. An extra `--file` can track an actual screenshot that’s safe to share in the project. Each handoff must match the plan’s `check` exactly with `--check` and cover every entry in `files` with `--file`.

Run `board` again in the next session. In the demo, the API developer reported a pass. The UI check is pending, so the reviewer must wait and the plan stays `blocked`. If a dependency gets a newer handoff, inspect the new result and record the dependent check again. At `ready_for_review`, follow the project’s own acceptance and approval process.

### What if the handoff says “passed” but a local check failed?

Read both columns on the same row. `tasks[].status` describes the handoff. `tasks[].feedback.status` describes the local evidence. For each task with a local `capture` record, `board` uses the same checks as `feedback`. Failed, stale, incomplete or unresolved checks block the task and its dependents. Writing `passed` in a handoff cannot clear that block.

| Option | If a task has no local record | Exit code for a blocked plan |
| --- | --- | --- |
| Default | Mark it `unknown` and keep the original handoff rules | 0 if the report was produced |
| `--require-current` | Same as default | 1 |
| `--require-verified` | Block until each task has a current handoff and `verified` local checks | 1 |

`board` is read-only and returns JSON by default. Add `--format markdown --lang en` for an English table. Invalid input, a corrupt journal or an unstable read returns 2. If a check is running, wait until it finishes before reading again.

The whole board defaults to `--route verify --action change`. Supply the actual `--action`, repeat `--route` in the original order and repeat `--risk` for additional risks. If routes vary by task or a check was bound to preflight conditions, run `feedback` separately with the original inputs for each task. The plan grants no permissions. See [local checks and handoffs](./practice_en.md).

For longer tasks, record the next step and any approvals needed with `--next` at each milestone. Add `--usage` or `--token-budget 50000` to the command for your plan to see [local measurements](./outcomes_en.md) (`observed`) for the listed subtasks, grouped by source. Missing data stays blank. Each source is compared with the budget separately. The warning cannot stop the model.
