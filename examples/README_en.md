# A handoff you can reproduce

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [Back to the kit](../README_en.md)

[Public project case study](./history/README_en.md) · [Protocol v1](../docs/protocol_en.md)

Run `python scripts/aios.py demo --packet` to generate a machine-readable handoff in a temporary project. Use `relay` to see the last check, rationale, failed attempts, next action and current gates together.

```sh
python scripts/aios.py demo --packet
```

From the kit root with Python 3.11+ and Git, run one command. No network, API key or model is needed.

```sh
python scripts/aios.py demo
```

| Scenario | Starting point | What the exercise checks |
| --- | --- | --- |
| [Single repository](./single-repository/) | Python manifest | A preview writes nothing. An initialized, uncommitted layer is still partial. |
| [Multi-repository workspace](./multi-repository/) | A web client and Java API | Discovery finds both Git roots. The shared layer records neither child's code nor a Git link. |
| [Existing project](./existing-project/) | Native instructions for note imports | Doctor catches the disconnected entry even with valid data. Adding a pointer preserves the original bytes. |

The demo copies only fixture files into fresh temporary directories and makes local example commits in them. It fills sample facts, checks the actual routes and validates the layer. It writes a successful validation handoff for `DEMO-7` and a distractor for `DEMO-70`. A fresh process must retrieve exactly the first record. Doctor must then report `ready`, and the temporary directories are cleaned up.

```sh
python scripts/aios.py demo --scenario existing-project --format json
python scripts/aios.py demo --scenario multi-repository
```

## Evaluate a real workflow

Use the same task, commit and client settings in two fresh sessions on disposable copies. Keep one copy unchanged and adopt the layer in the other. Ask each client to locate the test command and its working directory, recover the same handoff and explain the pending acceptance check. Make the same source evidence available in both copies.

Record correct answers, user corrections and elapsed time for each run. Repeat and keep failures. Report the project, model, number of trials and median time. Report token counts only if the client measures them. Demo output reports local file sizes and setup checks. It makes no claim about model quality or time saved.

## Check whether a handoff still applies in six states

Run this command from the kit root. In a temporary Git repository, the script records a passing result for `CART-7` and changes the example in stages. At each step it runs the cart test and checks the recorded inputs, `cart.py` and `test_cart.py`.

```sh
python scripts/aios.py benchmark --html cart.html
```

`cart.html` is a standalone diagnostic report captured at `logic-change`. Choose an unused `.html` path. Existing files are never overwritten. `--lang` sets only the HTML language and accepts `zh` (default), `en`, `ja` or `ru`. Run `python scripts/aios.py benchmark --format json` separately for the full six-state data.

| State | Change | Test exit code | Input check |
| --- | --- | --- | --- |
| `baseline` | Original test passes | 0 | `unchanged` |
| `docs-only` | Commit unrelated files such as documentation | 0 | `unchanged` |
| `local-change` | Replace multiplication with addition locally, before committing | 1 | `changed` |
| `logic-change` | Commit the faulty logic | 1 | `changed` |
| `restored` | Restore the original calculation | 0 | `unchanged` |
| `test-change` | Change only the expected test value from 18 to 19 | 1 | `changed` |

`reuse` counts decisions to accept the earlier pass. `false_reuse` counts those decisions where the current test failed. Trusting history alone (`history_only`) accepts six results, three incorrectly. Checking the inputs (`checked`) accepts three, none incorrectly. This fixed example reports `model_runs` of 0. It provides no measurements of AI efficiency, elapsed time or token usage.

## Summarize paired session measurements

Save the two observations below as UTF-8 in `pairs.json`. All numbers are fictional and illustrate the format only. `--pairs` summarizes the supplied data, skips the cart example and cannot be combined with `--html`.

```json
[{"pair":"cart-01","variant":"baseline","seconds":18.5,"correct":true,"completed":true,"repeated_errors":0,"corrections":1,"tokens":480},
 {"pair":"cart-01","variant":"aios","seconds":21,"correct":true,"completed":true,"repeated_errors":1,"corrections":0,"tokens":null}]
```

```sh
python scripts/aios.py benchmark --pairs pairs.json --format json
```

Supply a nonempty JSON array. Each nonblank `pair` string identifies two runs with the same task, revision and client settings. Include exactly one record with `variant` set to `baseline` and one set to `aios` per pair. `seconds` must be finite and nonnegative. `correct` and `completed` are booleans for correctness and task completion. `repeated_errors`, `corrections` and measured `tokens` must be nonnegative integers below 2⁵³. Omit `tokens` or use `null` if unmeasured.

`pairs` counts matched pairs. Each variant reports `median_seconds`, `median_tokens`, counts of correct and completed runs, and totals for repeated errors and user corrections. If any observation lacks a token measurement, both `median_tokens` values are `null`. The script cannot verify that session conditions matched or establish an efficiency gain.
