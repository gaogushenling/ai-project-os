# Plan checks and resume in a fresh session

[中文](./feedback.md) | **English** | [日本語](./feedback_ja.md) | [Русский](./feedback_ru.md)

Try the fictional repair. One check recovered, another regressed. Open the new `feedback.html` for the next action. The synthetic example leaves project records alone.

```sh
python scripts/aios.py plan --demo
python scripts/aios.py feedback --demo --html feedback.html --lang en
```

For a real change run `plan --target . --task CART-7 --staged` on the index or use `--base` with a full commit ID for committed changes through HEAD. See the [declared change](../examples/plan.json). Use `--action fix` and add risks such as `--risk boundary`. Use `--independent` only for separable work. All native tests, reviews and approval rules still apply.

For an existing Relay v1 project, replace the target, key and actions. Ensure the latest handoff covers the change, tests and relevant dependencies. Recheck and renew missing or outdated evidence first.

```sh
python scripts/aios.py feedback --target . --task CART-7 --route verify --action fix
```

1. Read the expected checks and `bind`. It covers the handoff, context, Git state and risks. A standalone `plan_sha256` has a different scope.
2. Use `capture --target . --task CART-7 --check focused --bind HASH --run --apply -- PROGRAM ARGS` with an approved program. Replace the ID, hash and command for each real check. Children inherit your privileges. A timeout stops only the direct child. Preserve human review and approvals. A no-op proves nothing.
3. Rerun `feedback` with identical inputs. With `--strict`, open items exit 1, invalid or busy inputs exit 2. Add `--html` and an unused local filename to read the report offline.

For preconditions use `--preflight-stdin --scope store linux test < examples/preflight.json` with an independently chosen scope and real facts dated today in UTC. Absent conditions are labeled. Stale evidence or missing scope needs review. Only selected handoff inputs and local records are covered. Inspect any uncommitted changes. `verified` confirms the specified records match, without certifying test adequacy or authorizing release.

The input count shows how many file digests still match the handoff. `observed_result` shows the latest run for the current binding. With local changes, a passing command keeps `state` at `pending` until you review the changes. Failures block delivery, including failures outside the plan. A stale binding hides the old result. Use `workspace` to inspect every declared repository.

## Resuming a task split across contributors

`--roles` groups existing checks by responsibility. A documentation edit can stay with one person. UI changes include a visual review. Suggestions do not launch agents or grant write access.

```sh
python scripts/aios.py plan --demo --roles
```

Keep a single handoff for simple work. Use `plan` to check scope and acceptance criteria. When work needs separate tracking, prepare a [shared plan](./protocol_en.md#board) with distinct IDs, owners, checks and write sets. Agree on interfaces first. Only independent tasks with clear ownership can run in parallel. One assistant can also work through them in sequence.

At milestones, record actual outcomes, blockers and next steps with `handoff`. On resumption, run `board`, then confirm the relevant `relay` routes and permissions for each action. Resolve conflicting writes before editing. Inspect UI changes in a browser and identify unverified behavior. Follow the project's independent review rules and return fixes to the owner. Use measured time and usage to assess parallel work.
