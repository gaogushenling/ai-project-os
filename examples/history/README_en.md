# When does a handoff need another check? Four real commits

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [Back to examples](../README_en.md)

Two lists share one JSON file. If one changes, can you still use a conclusion about the other? Run these commands at the root of a full Git clone of AI Project OS with Python 3.11+ and Git.

```sh
python scripts/aios.py case-study
python scripts/aios.py case-study --format json
```

The current CLI reconstructs three handoffs in a temporary directory. At [`142461c`](https://github.com/gaogushenling/ai-project-os/commit/142461c97736e568fb1f7d0ad8dad2862a5564ca) (v0.2.0) it captures the Superpowers `impacts` list in `references/recommended-integrations.json` and the `required` and `optional` lists under `entry_contract` in `assets/project-os/docs/ai/memory.json`. A separate check compares each list with its original values and order at every revision.

- [`ac65e31`](https://github.com/gaogushenling/ai-project-os/commit/ac65e31e0cdbb1f59800bd5488a5f2e96cdd285a) changed the default documentation language. All three lists stayed the same.
- [`8f714ec`](https://github.com/gaogushenling/ai-project-os/commit/8f714ec807963826b198e870ebf53ed8861274b6) added `external-write` to the Superpowers impacts.
- [`56494f0`](https://github.com/gaogushenling/ai-project-os/commit/56494f0aa944655ba1a50c7146c83a84d4aef3d6) (v0.3.0) retained that change and added `file_sha256` to the optional fields. The required fields stayed the same.

| Nine decisions | Reused | False reuse | Rechecks of true claims |
| --- | ---: | ---: | ---: |
| `history_only` | 9 | 3 | 0 |
| `revision_only` | 0 | 0 | 6 |
| `checked` | 5 | 0 | 1 |

Trusting the last pass gave three false reuses, counting the same catalog change once at each of the last two commits. Rechecking on every commit revisited six claims that still held. `resume --require-current` compared the selected file bytes and flagged all three outdated claims. It also flagged one true claim because required and optional fields share a file.

Use `--format json` to inspect the full commit IDs, original lists (`expected`) and later readings (`observed`). The script reads raw Git objects offline without switching branches or executing historical code. It recreates the reports for this exercise. The nine decisions share two files in one project and are correlated. No client performance, elapsed time or token use was measured.

If history is missing, use a full clone. For a shallow clone, check that `origin` points here before running `git fetch --unshallow origin` online. From a source archive you can still run `python scripts/aios.py benchmark`.

[Download the complete results](./results.json) · [Contribute a reproducible observation](../../CONTRIBUTING_en.md)
