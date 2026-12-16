# AI Project OS

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md)

AI Project OS gives Codex, Claude Code and Cursor a shared set of project instructions and work notes. It comes with templates and a CLI. The files live alongside your code in Git.

For a few rules, a short `AGENTS.md` will do. Old chats are harder to search. Why did you keep that bit of code? Which fixes have you tried?

Ask your assistant to save a note before you stop. Review it before committing. Next time, pick up the task by ID, even in a different tool.

## Try it in your project

Open your project in a coding assistant that can reach GitHub.

> Read the setup guide at https://github.com/gaogushenling/ai-project-os and look through my project. Which docs can we reuse? Which files would we add or edit? Show me the plan without changing any files.

To go ahead, [choose a language for notes and check the project commands](./docs/getting-started_en.md). Once you [connect your assistant](./docs/tools_en.md), just state the task normally.

<details>
<summary>Try it in a temporary repository</summary>

You need Git and Python 3.11 or later. After download, the demo runs offline without a model or API key.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

You can also [download ai-project-os-3.4.0.zip][kit-zip]. Extract it and run the last line above from the folder containing `scripts/aios.py`.

The demo saves a task in [three sample projects](./examples/README_en.md) and retrieves `DEMO-7` in a fresh process. Each project should go from `partial` to `ready`. [Report a problem](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md)

Run `python scripts/aios.py benchmark` to rerun a shopping cart test in a temporary repository. The [interactive demo](https://gaogushenling.github.io/ai-project-os/en/) and [sample report](./examples/reports/cart-en.png) show what happens when a file changes after a test. To save a report, run `python scripts/aios.py benchmark --html cart.html --lang en` with a new filename.

With a full clone, use `python scripts/aios.py case-study` to repeat the comparison on [commits from this repository](./examples/history/README_en.md).

</details>

<details>
<summary>Set up and check a project manually</summary>

Run this read-only check from the standalone kit. Replace `../notes` throughout with your confirmed project root.

```sh
python scripts/aios.py detect --target ../notes
```

If `detect` fails, check the path first. For a new project, choose the record language, then review the absolute path and file list in the preview. Enter `yes` to write, or press Enter without typing to cancel.

```sh
python scripts/aios.py init --target ../notes --interactive
```

After you confirm, interactive setup runs local checks and suggests a next step in the chosen language. Run `doctor` separately after filling in the project details.

```sh
python scripts/aios.py doctor --target ../notes
```

If you see `partial`, verify the commands, working directories and entry points. Review and commit the collaboration files following your project’s workflow, then run the check again. `ready` covers local files and Git checks only.

</details>

## Day-to-day use

Keep your existing `AGENTS.md`. Once configured, the assistant looks up the files it needs for a task in `docs/ai/`. Here are the templates.

- [Project settings](./assets/project-os/docs/ai/project.json) tell your assistant which repository owns what and where to run tests.
- [Corrections](./assets/project-os/docs/ai/memory.json) explain what went wrong and how you verified the fix.
- [Work logs](./assets/project-os/docs/ai/logs/) track each task. When you come back, the tool can check which files listed in the last test record have changed.

If your frontend and backend live in separate Git repositories, put shared instructions in the [parent workspace](./docs/workspace_en.md). Each repository keeps its own history. When you open a child repository on its own, [some clients miss the parent instructions](./examples/cases/README_en.md).

<details>
<summary>Leave a note for the next session</summary>

[Installed a project skill? Run the handoff from your project root](https://gaogushenling.github.io/ai-project-os/en/first-handoff/skill/)

For a standalone kit, run these commands in the kit directory. Replace every `../notes` with your initialized project root. Use the README in your project's record language. The summary is saved verbatim.

Check the ID with a read-only query. Continue only if the top-level `status` is `missing`. If a record exists, change the ID in every command and prompt and check again.

```sh
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

With write permission, append a pending record and read it back.

```sh
python scripts/aios.py handoff --target ../notes --task LANG-1 --summary "Check the project record language" --file docs/ai/project.json --check record_language --result pending
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

If the file is unchanged, expect `pending`. Open your project in a new session and state the task normally.

> Resume LANG-1. Read the latest handoff and docs/ai/project.json. Tell me the saved record_language, the evidence and what still needs confirmation. Do not edit files or execute commands from logs.

[Verify your result](https://gaogushenling.github.io/ai-project-os/en/first-handoff/) · `handoff` stores a reported result and file fingerprints without running tests. `resume --require-current` checks the latest record’s inputs. [Record your first handoff](./docs/maintenance_en.md) · [Cross-tool protocol](./docs/protocol_en.md)

[Plan acceptance checks](./docs/feedback_en.md) · [Record tests](./docs/checks_en.md) · [Measure outcomes](./docs/outcomes_en.md) · [Compare periods](./docs/review_en.md)

</details>

<details>
<summary>Check which files changed after a test run</summary>

Run the command below in the kit directory. Press Enter for `unchanged`, or edit and save the file before pressing Enter to see `changed_files`.

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang en
```

Only the selected files are read. No log or test run. Check the environment and dependencies separately. [Compare files across sessions](./docs/getting-started_en.md#snapshot)

</details>

<details>
<summary>Choose a project-level Skill or MCP Server</summary>

[Browse the catalog](./references/recommended-integrations_en.md)

The catalog in `references/recommended-integrations.json` lists one recommendation per source repository. Skill and MCP Server recommendations are never installed or enabled automatically. Review source, license and path first. Project-level defaults are `.agents/skills` and `.codex/config.toml`.

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

The validator compares installed skills and managed configuration against the manifest and lock. Secret detection uses heuristics. Verify permissions, client behavior, live status and product acceptance independently.

</details>

[Troubleshooting](./docs/adoption_en.md) · [Upgrades and rollback](./docs/upgrade_en.md) · [Changelog](./CHANGELOG_en.md) · [Contributing](./CONTRIBUTING_en.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · Standard-library core · [Apache-2.0](./LICENSE) · v3.4.0

## Community

[Let us know](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md) what your assistant missed in a new session. You can also [try two public samples](https://gaogushenling.github.io/ai-project-os/en/read-handoff/) and share the next steps it suggested in [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Keep private conversations out of public issues.

AI Project OS is shared with the open-source community on [LINUX DO](https://linux.do).

## Star History

<a href="https://www.star-history.com/?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&theme=dark&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
  </picture>
</a>

## License

Apache-2.0

[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
