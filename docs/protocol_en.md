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

By default exit 0 means the packet was produced. With `--require-current`, any other status than `current` returns 1. Invalid inputs, routes, project files or protocol versions return 2. Only the latest entry by log date and line number counts. Working file bytes include local edits and line endings. Deletions matter. The revision is informational.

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
