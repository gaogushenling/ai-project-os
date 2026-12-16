# Help improve AI Project OS

[中文](./CONTRIBUTING.md) | **English** | [日本語](./CONTRIBUTING_ja.md) | [Русский](./CONTRIBUTING_ru.md)

[Share a handoff](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md) · [Case studies](./examples/cases/README_en.md)

[Try in your AI chat](https://gaogushenling.github.io/ai-project-os/en/read-handoff/) · No installation needed

Tried samples A and B in Claude Code or Cursor? Summarize each recommendation in [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Comments are public. Leave out chat transcripts.

A reproducible adoption problem is a useful first contribution. Start with [the offline examples](./examples/README_en.md). Try the same task from your editor and note the first instruction, directory or command that was wrong.

- [Report a setup or upgrade problem](https://github.com/gaogushenling/ai-project-os/issues/new?template=bug_report.md). Include the smallest synthetic folder layout and the exact failed command.
- [Suggest a workflow](https://github.com/gaogushenling/ai-project-os/issues/new?template=workflow.md). Describe the user outcome and what evidence would convince you it works.
- For a client compatibility report, include the client version, starting directory, overrides and what the agent actually read. Follow the [client checklist](./docs/tools_en.md).

Remove credentials, real handoffs, private hostnames and local paths. Keep sensitive reports out of public issues. Contributions in Chinese, English, Japanese and Russian are welcome.

## Contribute a reproducible observation

Choose one command. The first replays [this repository’s history](./examples/history/README_en.md) in a full clone. For real paired observations, prepare a local `pairs.json` in the [paired format](./examples/README_en.md) and run the second command.

```sh
python scripts/aios.py case-study --format json
python scripts/aios.py benchmark --pairs pairs.json --format json
```

Match the task, revision, available evidence, model and tool configuration. Use fresh sessions and alternate which condition runs first. Define timing boundaries, correctness, completion and repeated errors before you start. Keep failures, ties and slowdowns. Omit unmeasured token counts or use `null`.

[Submit a report](https://github.com/gaogushenling/ai-project-os/issues/new?template=evidence.md) with versions, public reproduction steps, an anonymized summary and limitations. Leave out raw conversations and private project files.

## Before a pull request

Use Python 3.11+ and Git. Run from the root of the kit.

```sh
python -m unittest discover -s tests -v
python scripts/aios.py check --demo
git diff --check
```

Keep the runtime standard-library only. Add a regression test, describe the smallest user-visible change, and update all four languages. Use temporary projects. Verify previews leave files unchanged and any write has a recovery path. For a protocol update, preserve the previous released templates as a baseline and test a customized upgrade and rollback.

## Documentation languages

Chinese uses the unsuffixed filename. English, Japanese and Russian use `_en.md`, `_ja.md` and `_ru.md`. Keep the language switcher on each page, link to guides in the reader's language and preserve commands. The old `_zh.md` files point to the Chinese edition.

## What helps us prioritize

The most useful reports include existing rules that need to coexist, clients that cannot discover a parent layer, and repeated corrections that cost a maintainer time. Report observed results and limitations. The demo checks local behavior only.
