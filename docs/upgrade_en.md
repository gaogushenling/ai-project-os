# Upgrade a collaboration layer

[中文](./upgrade.md) | **English** | [日本語](./upgrade_ja.md) | [Русский](./upgrade_ru.md)

Run these commands from the kit with Python 3.11 or newer. Select the existing collaboration root. Stop other writers and review uncommitted changes first.

```sh
python -B scripts/upgrade.py --target <root> --dry-run
python -B scripts/upgrade.py --target <root> --apply
```

Omitting the action also previews. Preview creates no files. The upgrade covers only `AGENTS.md` and `.agents/skills/project-memory/SKILL.md`. It leaves facts, routes, memory, logs, installed capabilities, locks and ignore rules intact. Review new routes separately. Check the final diff and record the two reviewed files in the owning repository if appropriate. The only Git operation is a local, read-only ignore check before saving a backup.

## Customized instructions

The tool identifies the version of each file separately. Use the preview above to check which files show `change` or `preserve`. Avoid editing markers to bypass the merge or using `init --force` to overwrite customized instructions.

- A single `<!-- AI Project OS 0.2.0 -->` marker selects the complete bundled `0.2.0` template as the baseline for a three-way merge of the local file and the `0.3.0` template. No `--from-version` argument is needed.
- A single `<!-- AI Project OS 0.3.0 -->` marker preserves the file and its local rules. A marker identifies the version without certifying the contents. Duplicate, conflicting or unsupported markers in either file stop the entire upgrade.
- Unmarked files from `be6078b` are still supported. The tool recognizes the full original template even with a local header or footer. For edits inside that template, check Git history first. Only after confirming that origin, add `--from-version be6078b` to both preview and apply commands. Compare other origins manually.

The merge preserves independent line edits, local UTF-8 BOM and CRLF. Overlapping edits or competing insertions at the same position stop both updates before writing. Compare the old baseline, local rules and new template, resolve the conflict manually, then review and preview again.

## Recover a previous version

An actual change first saves original text, the source and target versions, and expected post-upgrade hashes under `.agents/local/upgrades/`. These records can contain private project instructions. Keep them local and use only a trusted rollback ID from this project's upgrade output. Each ID is the SHA-256 of the record.

Inside a Git working tree, the upgrade checks the exact prospective JSON file with `git check-ignore` before creating its backup directory or writing either protocol. If Git cannot confirm the file is ignored, the upgrade stops. Check for later negations and nested `.gitignore` files that override `.agents/local/`, then rerun the preview and apply steps. Preview alone does not create or check a backup ID. A directory outside Git can still use a local backup.

```sh
python -B scripts/upgrade.py --target <root> --rollback <id> --dry-run
python -B scripts/upgrade.py --target <root> --rollback <id>
```

Rollback checks the backup and all affected files before restoring anything. Later changes to any affected file block the whole rollback. Compare manually with the saved originals in that case. The record remains available after rollback.

Ordinary layer validation runs before and after writing. Errors block the operation. Each replacement is atomic per file. If an observed write or validation failure occurs, the tool attempts to restore the previous bytes and refuses to overwrite concurrent edits. A process crash, storage failure or another writer can require manual recovery. Keep an independent backup. Run [the validator](./getting-started_en.md) separately with `--strict` to treat warnings as failures.
