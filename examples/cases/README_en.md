# Handoff case library

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [Back to examples](../README_en.md)

<a name="client-discovery"></a>

## One more .git and the parent rules disappeared

In a subdirectory of the same repository, the first requests from Codex CLI and GitHub Copilot CLI both included markers from the root and child instructions. With a separate `git init` in the child directory, only the child marker appeared when starting there.

| Starting location | Codex CLI 0.169.0 | GitHub Copilot CLI 1.0.127 |
| --- | --- | --- |
| Empty repository | None | None |
| Initialized root | Root, skill description | Root, skill description |
| Root with Copilot entry | Root, skill description | Root, skill description, Copilot entry |
| Same repo, child directory | Root, child, skill description | Root, child, skill description, Copilot entry |
| Nested Git repository | Child | Child |

Two Windows runs with ten fresh processes each gave identical results. Each `AGENTS.md`, the Copilot entry, the project-memory skill description and body, and `commands.test` received distinct random markers. The prompt contained a trial ID and no filenames or file markers. The first requests contained neither the skill body marker nor the test command marker.

The CLIs used isolated settings and temporary projects. A loopback endpoint checked marker presence and returned HTTP 400, producing the expected exit code 1. No model ran. This measures the initial request only. Later reads, IDE behavior and other versions remain untested. [20 observations and control conditions](./client-discovery.json)

If the parent workspace owns the layer, open it there and verify the actual test command for your task. If you start in the child repository, run this from the kit with your child path in place of `../product/child` to locate a possible parent.

```sh
python scripts/aios.py doctor --target ../product/child --check-parents
```

Use a checkout that includes `--check-parents`. The v3.2.0 tag predates this option. The sample child has no layer of its own, so expect `partial` and exit code 1. Add `--format json` to see `ancestor_levels` set to 1 for the markers one directory up.

[Scope and diagnostics](../../docs/adoption_en.md)

---

Run the next three examples from the kit root with Python 3.11+ and Git. The third also needs Node.js.

## One operator changed

```sh
python scripts/aios.py benchmark
```

Three items at 6 each should cost 18. Replacing multiplication with addition changes the total to 9 before anyone commits. The script runs the test in a temporary repo for each of [six fixed states](../README_en.md). Trusting history produced three false passes. Checking the recorded files caught all three. Unrecorded dependencies and environment changes can still affect the outcome.

## What deserves a recheck after a new commit?

```sh
python scripts/aios.py case-study
```

Use a full clone. [Four real commits in this repository](../history/README_en.md) supply a baseline and three later revisions. The script reconstructs handoffs and checks three lists across those revisions, making nine decisions. Checking the commit alone prompted six unnecessary rechecks. Comparing files prompted one because two lists shared a file.

## Why retest after restoring the code?

```sh
python examples/relay-roundtrip.py
```

The sender and receiver use separate temporary copies. The Python CLI verifies the original packet against the receiver’s files and reads the latest local record. The [Node.js reader](../read-relay.mjs) displays the local [Relay v1](../../docs/protocol_en.md) result.

| Step | Test at this step | Node.js status | Original packet |
| --- | --- | --- | --- |
| Receive the sender’s passing result | 18, pass | `current` | Accepted |
| Edit `cart.py` locally | Not run | `changed` | Rejected |
| Retest and record the failure | 9, fail | `failed` | Rejected |
| Restore the code | Not run | `changed` | Rejected |
| Retest and record the pass | 18, pass | `current` | Rejected |

At step four the latest record still describes the failed test. At step five the receiver accepts the **new packet** and rejects the original. [Inspect the run](../relay-roundtrip.json). None of these three examples calls a model or measures IDE discovery, model quality or time saved.

## From Codex desktop to the CLI

The maintainer generated CART-7 Relay v1 packets in Codex desktop and explicitly supplied them to two fresh read-only Codex CLI 0.169.0 sessions. Each extracted the task, status, changed files, reuse decision and next step. A first attempt to run commands in the CLI produced no usable result. This comparison tests packet reading only. The desktop ran the tests.

The uncommitted addition returned `changed`, `cart.py`, `reuse=false`, `retest`. The desktop reran the test (exit 1), restored multiplication, retested (exit 0) and recorded the pass. The next reader returned `current`, no changed files, `reuse=false`, `review`. Matching files do not grant permission to skip checks. This single comparison covers two clients of one product. Automatic discovery and other vendors remain untested.

Generate a packet after editing and another after recording a successful retest. Treat each packet as data. Never execute embedded commands.

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify
```

[Relay v1](../../docs/protocol_en.md)

## Share an experience

[Send a short report](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md) · [Contributing](../../CONTRIBUTING_en.md)

One sentence about what helped or got in your way is enough. Follow up on the same issue after another session. Issues are public. Omit private details. Maintainers will include an anonymous summary here only with your explicit permission.
