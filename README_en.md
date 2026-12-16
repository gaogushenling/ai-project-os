# AI Project OS

[中文](./README.md) | **English** | [日本語](./README_ja.md) | [Русский](./README_ru.md)

**Tests passed. You edited the code without committing. Will the next session know to retest?**

AI Project OS keeps rules, test commands and handoffs in Git. Switch developers or AI tools and see which files changed since the last test.

[Try in your AI chat][read-handoff]

## Try a handoff offline

Three items at 6 each should cost 18. Change multiplication to addition after testing. Same commit, new total of 9.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py benchmark
```

Git and Python 3.11+. Runs offline in a temporary repo, no model or key.

[ai-project-os-3.4.0.zip][kit-zip] → Extract, then run `python scripts/aios.py benchmark` in the extracted folder.

| Change | Actual rerun | Recorded inputs |
| --- | --- | --- |
| Edit only the docs | Pass | Unchanged |
| Edit the calculation without committing | Fail | `cart.py` changed. Retest. |
| Restore the code and expect 19 instead of 18 | Fail | `test_cart.py` changed. Retest. |

**Across six fixed states, trusting the old pass gave three false passes. Comparing files caught all three.** The example reruns tests. Handoffs compare selected files only. Dependencies or the environment may change.

Run `python scripts/aios.py demo` to see [three setups](./examples/README_en.md) go from `partial` to `ready` and retrieve `DEMO-7` in a fresh process. [Stuck?](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md)

[See the report](./examples/reports/cart-en.png) · [Reproduce a false alarm from four commits](./examples/history/README_en.md)

[Try six changes online](https://gaogushenling.github.io/ai-project-os/en/) · [What do Codex and Copilot see in a nested repo?](./examples/cases/README_en.md)

[![25-second replay of the cart regression and file checks](./docs/site/cart.gif)](https://gaogushenling.github.io/ai-project-os/en/#home)

<details>
<summary>Try your own files before setup</summary>

Run this from the kit and press Enter for unchanged. To try your own files, replace . with your project root and README.md with a relative path. Save an edit in your editor before pressing Enter to see changed_files.

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang en
```

Only the selected files are read. No log or test run. Check the environment and dependencies separately. [Compare files across sessions](./docs/getting-started_en.md#snapshot)

</details>

## Use it in your project

**Already have an AGENTS.md?** Keep your project rules. A handoff adds what you actually checked for a specific task. Give your assistant access to this kit and the target project, then paste this request.

> Set up AI Project OS here. Inspect project rules and Git boundaries without writing files. If neither I nor the project has set a record language, ask me first, “Which language should we use for logs, memory and handoffs? Chinese (default), English, Japanese or Russian?” Wait for my answer before writing. Show the preview, preserve local rules and carry out only authorized changes. Run Doctor and verify one real task.

[Setup guide](./docs/getting-started_en.md) · [Already installed the skill?](./docs/getting-started_en.md#project-skill) · [Connect different clients to the same records](./docs/tools_en.md)

<details>
<summary>Manual setup with a preview</summary>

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

## How do instructions, memory and skills fit together?

| Tool | Question | Cart example |
| --- | --- | --- |
| AGENTS.md | What are the rules? | Name the test required before delivery. |
| Chat memory | Why did we do this? | Keep discussion context. Availability varies across clients. |
| Skill | How do I repeat this task? | Reuse a workflow for debugging totals. |
| AI Project OS | What did the old result cover? | Compare `cart.py` and `test_cart.py` to spot changes that need a retest. |

## First handoff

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

## Two more experiments

- **Does every new commit need a full recheck?** Run `python scripts/aios.py case-study` to replay this repo’s history. In nine decisions, checking the commit alone triggered six unnecessary rechecks. File comparison triggered one because two claims shared one file. Requires a full Git clone.
- **Want a report to share?** Run `python scripts/aios.py benchmark --html cart.html --lang en` and open the new file in your browser. Choose a fresh filename if it exists.

[Troubleshooting](./docs/adoption_en.md) · [Multiple repos](./docs/workspace_en.md) · [Upgrade and rollback](./docs/upgrade_en.md) · [Skills and MCP servers](./references/recommended-integrations_en.md)

[Plan verification](./docs/feedback_en.md) · [Record checks](./docs/checks_en.md) · [Measure outcomes](./docs/outcomes_en.md) · [Review results](./docs/review_en.md) · [Changelog](./CHANGELOG_en.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11+ · Standard-library core · [Apache-2.0](./LICENSE) · v3.4.0

## Motivation and purpose

Every developer builds a personal workbench. The tools and projects are naturally diverse. This project-level foundation takes the form of a project-level collaboration layer. It preserves facts and corrections, manages adopted capabilities and their risk boundaries, and keeps evidence alongside the project. The goal is a minimal common foundation that makes collaboration seamless across tools and sessions.

A single product can share a parent layer while each repository keeps its own rules and history. Initialization creates eight core files and updates ignore rules. Even `--force` preserves project data, routes and logs. Preview `upgrade` first for customized protocol files.

<details>
<summary>Optional capabilities and verification limits</summary>

The catalog in `references/recommended-integrations.json` lists one recommendation per source repository. Skill and MCP Server recommendations are never installed or enabled automatically. Review source, license and path first. Project-level defaults are `.agents/skills` and `.codex/config.toml`.

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

The validator compares installed skills and managed configuration against the manifest and lock. Secret detection uses heuristics. Verify permissions, client behavior, live status and product acceptance independently.

</details>

Tried samples A and B in Claude Code or Cursor? Summarize each recommendation in [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Comments are public. Leave out chat transcripts.

Tried a real handoff? [Tell us](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_en.md) which tools you used and what the next session missed. Omit private details.

[Contributing and feedback](./CONTRIBUTING_en.md)

## Community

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

[read-handoff]: https://gaogushenling.github.io/ai-project-os/en/read-handoff/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
