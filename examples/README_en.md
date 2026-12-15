# A handoff you can reproduce

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [Back to the kit](../README_en.md)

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
