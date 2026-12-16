# Inspecting an AI Project OS workspace

[中文](./adoption.md) | **English** | [日本語](./adoption_ja.md) | [Русский](./adoption_ru.md)

Run these commands from the kit with Python 3.11 or newer. Replace `<root>` with the collaboration root of one product. The scripts stay in the kit. See [Getting started](./getting-started_en.md) for scope selection, initialization, Git ownership and rollback.

## Before adoption

```sh
python -B scripts/detect.py --target <root> --format json
```

This local survey works before initialization. Manifest scanning covers the root and two directory levels below it, skipping hidden and common generated directories. It limits discovery to 128 directories and 4,096 scanned entries. It reads at most 1 MiB of each selected manifest plus one byte to check the limit. It skips links and does not run project commands, build files, hooks or CI. You can omit `--format json` for a readable summary.

When local markers are absent, `detect` and `doctor` suggest `--check-parents`. Opt in to check metadata for `docs/ai/project.json` and `docs/ai/routes.json` in successive parent directories. The check never opens those files. It stops at a partial pair, a link or an inaccessible path. When a pair is found, `ancestor_levels` in JSON gives the distance upward. Otherwise the field is omitted. Confirm the product boundary yourself. The target and its reported status stay local. [What do Codex and Copilot see in a nested repo?](../examples/cases/README_en.md#client-discovery)

- `repositories` lists Git markers, including linked worktrees. Confirm ownership and product boundaries separately.
- `evidence` gives relative source paths for Node, Python, Maven, Compose, CI and instruction markers. The survey reports recognized framework names from direct Node dependencies, simple Python version constraints and direct service counts for block-style Compose mappings. In GitHub and Gitea workflow directories it inspects up to 64 entries and lists known literal check actions such as `test` and `lint`. It omits shell text, arguments and private dependency names. These conservative hints do not resolve YAML aliases, variables or reusable workflows. Missing details mean unknown.
- `commands` lists unverified candidates with the command name, working directory, source and basis. For example, a test script declared in a subdirectory belongs to that directory. Review the script body and hooks locally before running it.
- `unknown` identifies checks that need local knowledge. Review filenames and relative paths before sharing any report.

After initialization, preview the candidates and review the working tree. To populate a narrow subset of existing command slots, explicitly run:

```sh
python -B scripts/detect.py --target <root> --apply --format json
```

Only an empty string or literal `TODO` in an existing `commands` slot in `docs/ai/project.json` is eligible. The script accepts named root Node scripts (`dev`, `test`, `lint`, `build`, `start`, `typecheck`) when the manager is identified by a package manager declaration or lockfile and the candidate is unambiguous. It writes a command and relative working directory. It leaves nulls, custom values, subprojects, inferred commands and unrelated data alone. A changed file is serialized as indented UTF-8 JSON. Review the diff and verify each proposed command before relying on it. An empty `applied` list means no fields were written. Detection exits 0 on success or 1 for a target or update failure.

## After adoption

```sh
python -B scripts/doctor.py --target <root> --format json
```

The doctor is read-only. It runs the kit validator and local Git queries. Its four checks remain independent.

| Check | What the result establishes |
| --- | --- |
| `data` | Whether the existing validator reports errors, warnings or unresolved placeholders. Run the validator locally for details. |
| `entry` | Whether the root `AGENTS.md` mentions `.agents/skills/project-memory/SKILL.md` and that loader mentions `docs/ai/routes.json`. Preserve existing project rules when adding missing references. |
| `git` | Whether Git identifies the selected directory as its own working tree root. |
| `records` | Whether HEAD contains the core files, ignore rules and daily logs and those paths have no pending changes. Unrelated working files are outside this check. |

For an unconfirmed root entry, preview `python -B scripts/aios.py bridge --target <root> --tool codex`. Review the proposed pointer alongside the existing rules before applying it.

`ready` exits 0 when all four checks pass without warnings. `partial` exits 1 and includes suggested next actions. Neither result proves that an assistant discovered the entry, a tool connected, a remote received a commit or a product passed acceptance. Confirm those separately with the actual client and target environment.

## Stack and local dependencies

`profile` scans the root and two directory levels offline. It labels manifests by number unless you add `--show-paths` locally. `workspace` and `relative-path` mark explicit references. Confirm `name-candidate` matches yourself. Nearby npm lock checks compare root declarations only. Skill and MCP checks cover declarations, locked versions and local content. Verify runtime and upstream status separately.

```sh
python scripts/aios.py profile --target ../notes --task "browser test" --format json
```
