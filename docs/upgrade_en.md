# Upgrade a collaboration layer

[中文](./upgrade.md) | **English** | [日本語](./upgrade_ja.md) | [Русский](./upgrade_ru.md)

## After updating the kit

Kit v3.7.0 keeps the 3.2.0 templates and Relay v1. If your project already uses those templates, update only the kit. Keep your project files and skip initialization and migration.

Single-task handoffs, the recording language and history stay intact. `board` checks local results when available. With no measurements it still shows progress from handoffs. Add `--require-verified` to block review when evidence is missing.

The retry limit is off by default. When using `capture --retry-limit`, include the inputs, command and timeout in the `--bind` digest. Recompute it when these change. The kit never edits rules, builds a CodeGraph index, installs tools, enables hooks or changes permissions automatically.

[Try the optional features](./practice_en.md)

## Upgrading older collaboration templates

Run these commands from the kit with Python 3.11 or newer. Replace `../notes` with your existing collaboration root. Stop other writers and review uncommitted changes first. Run the first command and review its output before applying the update.

```sh
python scripts/aios.py upgrade --target ../notes --dry-run
python scripts/aios.py upgrade --target ../notes --apply
```

The default preview lists file operations. Add `--diff` to `--dry-run` for a line-by-line preview of an upgrade or rollback. Use a trusted terminal as the output may include private instructions. Write operations reject this option.

Omitting the action also previews. Preview creates no files. The upgrade covers only `AGENTS.md` and `.agents/skills/project-memory/SKILL.md`. It leaves facts, routes, memory, logs, installed capabilities, locks and ignore rules intact. Review new routes separately. Check the final diff and record the two reviewed files in the owning repository if appropriate. The only Git operation is a local, read-only ignore check before saving a backup.

Upgrading from 3.1.0 preserves `record_language` in `docs/ai/project.json` and all existing logs. To check your current setup, run `python scripts/aios.py doctor --target ../notes` without reinitializing.

[Check conditions and preserve first attempts](./checks_en.md) · Upgrades from 2.0 preserve Relay v1, existing observations and local rules. The new journal stays local.

[Plan checks and resume in a fresh session](./feedback_en.md) · Upgrading from 2.3 preserves records and local rules. Feedback reads the current checkout's journal.

## Upgrade from 1.4 to 2.0

Version 2.0 keeps Relay v1, v1 observations and existing `ai-project-os:native:v1` pointers. Projects using these pointers need no entry rewrite. To undo consecutive upgrades from 1.3 to 1.4 and then 2.0, first use the 2.0 backup ID to restore 1.4, then use the previous ID to restore 1.3. Preview each rollback and review local differences first.

## Connect two project-owned entries

Use `--native` when the project maintains both `AGENTS.md` and `.agents/skills/project-memory/SKILL.md` without template version markers. Both files must be nonempty and the layer must pass ordinary validation. Check local version references and required checks at the collaboration root. Review the first command’s diff before running the second.

```sh
python scripts/aios.py upgrade --target ../notes --native --dry-run --diff
python scripts/aios.py upgrade --target ../notes --native --apply
```

The tool appends one `ai-project-os:native:v1` block to each file. They point to project memory and task routes respectively. Original bytes and existing Codex pointers remain intact. Maintain local rules and version references outside the blocks. The tool assigns no template version to your text.

New blocks use the project's record language, falling back to Chinese. For English, Japanese or Russian, add `--lang en`, `--lang ja` or `--lang ru` to both commands. Subsequent runs of plain `upgrade` recognize the pair and append nothing. Missing, duplicate, edited or mismatched blocks stop the operation, as does requesting a different language for existing blocks.

For a multi-repository workspace, run once at the chosen collaboration root. Nested Git repositories on an entry or backup path block the operation. Use `--native` separately from `--from-version` and `--rollback`. The ordinary rollback commands below restore both originals.

## Customized instructions

The tool identifies the version of each file separately. Use the preview above to check which files show `change` or `preserve`. Avoid editing markers to bypass the merge or using `init --force` to overwrite customized instructions.

- A single `<!-- AI Project OS 0.2.0 -->`, `<!-- AI Project OS 0.3.0 -->`, `<!-- AI Project OS 1.0.0 -->`, `<!-- AI Project OS 1.3.0 -->`, `<!-- AI Project OS 1.4.0 -->`, `<!-- AI Project OS 2.0.0 -->`, `<!-- AI Project OS 2.3.0 -->`, `<!-- AI Project OS 3.0.0 -->`, `<!-- AI Project OS 3.0.1 -->` or `<!-- AI Project OS 3.1.0 -->` marker selects the corresponding bundled template for a three-way merge with the local file and the `3.2.0` template. The files can come from different versions. Omit `--from-version`.
- A single `<!-- AI Project OS 3.2.0 -->` marker preserves the file and its local rules. A marker identifies the version without certifying the contents. Duplicate, incomplete, conflicting or unsupported markers in either file stop the entire upgrade.
- If a project-owned `AGENTS.md` has no version marker and retains the exact pointer added by `bridge --tool codex`, the upgrade preserves the entire file and merges only the project memory skill. Review edited pointers manually.
- Unmarked files from `be6078b` are still supported. The tool recognizes the full original template even with a local header or footer. For edits inside that template, check Git history first. Only after confirming that origin, add `--from-version be6078b` to both preview and apply commands. Compare other origins manually.

Upgrading only changes the entry files. An existing `.agents/local/observations.jsonl` stays untouched. Its contents are never read or copied into the rollback backup. Neither upgrading nor rolling back creates or clears observations.

The merge preserves independent line edits, local UTF-8 BOM and CRLF. Overlapping edits or competing insertions at the same position stop both updates before writing. Compare the old baseline, local rules and new template, resolve the conflict manually, then review and preview again.

## Recover a previous version

An actual change first saves original text, the source and target versions, and expected post-upgrade hashes under `.agents/local/upgrades/`. These records can contain private project instructions. Keep them local and use only a trusted rollback ID from this project's upgrade output. Each ID is the SHA-256 of the record.

Inside a Git working tree, the upgrade checks the exact prospective JSON file with `git check-ignore` before creating its backup directory or writing either protocol. If Git cannot confirm the file is ignored, the upgrade stops. Check for later negations and nested `.gitignore` files that override `.agents/local/`, then rerun the preview and apply steps. Preview alone does not create or check a backup ID. A directory outside Git can still use a local backup.

Replace `ROLLBACK_ID` with the full ID printed during the upgrade. Review the preview before restoring.

```sh
python scripts/aios.py upgrade --target ../notes --rollback ROLLBACK_ID --dry-run
python scripts/aios.py upgrade --target ../notes --rollback ROLLBACK_ID
```

Rollback checks the backup and all affected files before restoring anything. Later changes to any affected file block the whole rollback. Compare manually with the saved originals in that case. The record remains available after rollback.

Ordinary layer validation runs before and after writing. Errors block the operation. Each replacement is atomic per file. If an observed write or validation failure occurs, the tool attempts to restore the previous bytes and refuses to overwrite concurrent edits. A process crash, storage failure or another writer can require manual recovery. Keep an independent backup. Run [the validator](./getting-started_en.md) separately with `--strict` to treat warnings as failures.
