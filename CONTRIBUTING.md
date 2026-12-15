# Help improve AI Project OS

**English** | [中文](./CONTRIBUTING_zh.md)

A reproducible adoption problem is a useful first contribution. Start with [the offline examples](./examples/). Try the same task from your editor and note the first instruction, directory or command that was wrong.

- [Report a setup or upgrade problem](https://github.com/gaogushenling/ai-project-os/issues/new?template=bug_report.md). Include the smallest synthetic folder layout and the exact failed command.
- [Suggest a workflow](https://github.com/gaogushenling/ai-project-os/issues/new?template=workflow.md). Describe the user outcome and what evidence would convince you it works.
- For a client compatibility report, include the client version, starting directory, overrides and what the agent actually read. Follow the [client checklist](./docs/tools.md).

Remove credentials, real handoffs, private hostnames and local paths. Keep sensitive reports out of public issues. English and Chinese contributions are welcome.

## Before a pull request

Use Python 3.11+ and Git. Run from the root of the kit.

```sh
python -m unittest discover -s tests -v
python scripts/aios.py check --demo
git diff --check
```

Keep the runtime standard-library only. Add a regression test, describe the smallest user-visible change, and update both languages. Use temporary projects. Verify previews leave files unchanged and any write has a recovery path. For a protocol update, preserve the previous released templates as a baseline and test a customized upgrade and rollback.

## What helps us prioritize

The most useful reports include existing rules that need to coexist, clients that cannot discover a parent layer, and repeated corrections that cost a maintainer time. Report observed results and limitations. The demo checks local behavior only.
