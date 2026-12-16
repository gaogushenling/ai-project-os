# Share project instructions across tools

[中文](./tools.md) | **English** | [日本語](./tools_ja.md) | [Русский](./tools_ru.md)

For a tool change, use the [relay protocol](./protocol_en.md) to review the latest report and every applicable route in the receiver’s checkout. A packet or logged command cannot authorize an action.

Keep project facts in one place. Open the collaboration root in your editor. Check the instructions already in effect before adding a pointer. Skip the bridge if the client already loads the right root instructions.

| Client and reference | Tool option | File at the collaboration root |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/guides/agents-md/) | `codex` | `AGENTS.md` with a pointer to project memory |
| [Claude Code](https://code.claude.com/docs/en/memory) | `claude` | `CLAUDE.md` |
| [Cursor project rules](https://cursor.com/docs/context/rules) | `cursor` | `.cursor/rules/ai-project-os.mdc` |
| [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions) | `copilot` | `.github/copilot-instructions.md` |

## [What do Codex and Copilot see in a nested repo?](../examples/cases/README_en.md#client-discovery)

Starting in a separate child repository? Check whether the client sees the parent rules. These commands keep the target fixed and also look for markers above it.

```sh
python scripts/aios.py detect --target ../product/child --check-parents
python scripts/aios.py doctor --target ../product/child --check-parents
```

[Scope and diagnostics](./adoption_en.md)

## Connect an existing project

Initialize the layer first. When an existing `AGENTS.md` has no link to the project-memory skill, preview the appended lines from the kit root. Here `../notes` is the example project path.

```sh
python scripts/aios.py bridge --target ../notes --tool codex
python scripts/aios.py bridge --target ../notes --tool codex --apply
```

For a client that needs an additional entry, choose its tool option. Preview first.

```sh
python scripts/aios.py bridge --target ../notes --tool claude
python scripts/aios.py bridge --target ../notes --tool claude --apply
```

Existing Markdown is preserved byte for byte before the appended block. Repeating the command leaves the block alone. A modified managed block or a pre-existing custom Cursor rule at the chosen filename requires manual review. An existing pointer written in different words may need manual reconciliation. Review the diff before committing. For removal, remove only the block delimited by `ai-project-os:begin` and `ai-project-os:end` or remove a newly created file if still unmodified.

## Verify in the actual client

Run the comparison command below from the standalone kit, replacing `../notes` with your project root. For a project skill, run `python -B .agents/skills/ai-project-os/scripts/aios.py context --target . --route verify` from the initialized project root.

Start a fresh session at the project root. Ask the client to list the applicable instruction files, the test working directory and the first verification gate for a test task, without editing or running commands. Compare its answers with `docs/ai/project.json` and `python scripts/aios.py context --target ../notes --route verify`. Repeat from a child repository if you use one. Record client version, workspace root, observed sources and any overrides.

Automated tests cover the generated files, preservation of local rules and idempotency. Each client's loading behavior depends on its settings, version and workspace. Check it separately. The pointers grant no permissions, enable no integrations and copy no memory.
