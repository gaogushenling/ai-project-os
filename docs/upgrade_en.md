# Upgrade a collaboration layer

[中文](./upgrade.md) | **English** | [日本語](./upgrade_ja.md) | [Русский](./upgrade_ru.md)

Run these commands from the kit with Python 3.11 or newer. Select the existing collaboration root. Stop other writers and review uncommitted changes first.

```sh
python -B scripts/upgrade.py --target <root> --dry-run
python -B scripts/upgrade.py --target <root> --apply
```

Omitting the action also previews. Preview creates no files. The upgrade covers only `AGENTS.md` and `.agents/skills/project-memory/SKILL.md`. It leaves facts, routes, memory, logs, installed capabilities, locks and ignore rules intact. Review new routes separately. Check the final diff and record the two reviewed files in the owning repository if appropriate. The only Git operation is a local, read-only ignore check before saving a backup.

## Customized instructions

The kit ships the exact two templates from `be6078b`. A complete original template can be recognized even with a local header or footer. The current `0.2.0` version marker preserves existing customizations on subsequent runs. A marker identifies a version and does not certify the text. Duplicate or unsupported markers in either protocol stop the whole upgrade, even if the file also contains a complete current template.

If the origin is unknown, check repository history. Only after verifying that the local edits were based on `be6078b`, add `--from-version be6078b` to the preview and apply commands. The tool compares each local file and the incoming template to that baseline. It preserves independent line edits, including local UTF-8 BOM and CRLF. Overlapping edits or competing insertions stop both updates before writing. Resolve conflicts manually against the old and new templates and review the result. For any other origin, compare manually.

## Recover a previous version

An actual change first saves original text, the source and target versions, and expected post-upgrade hashes under `.agents/local/upgrades/`. These records can contain private project instructions. Keep them local and use only a trusted rollback ID from this project's upgrade output. Each ID is the SHA-256 of the record.

Inside a Git working tree, the upgrade checks the exact prospective JSON file with `git check-ignore` before creating its backup directory or writing either protocol. If Git cannot confirm the file is ignored, the upgrade stops. Check for later negations and nested `.gitignore` files that override `.agents/local/`, then rerun the preview and apply steps. Preview alone does not create or check a backup ID. A directory outside Git can still use a local backup.

```sh
python -B scripts/upgrade.py --target <root> --rollback <id> --dry-run
python -B scripts/upgrade.py --target <root> --rollback <id>
```

Rollback checks the backup and all affected files before restoring anything. Later changes to any affected file block the whole rollback. Compare manually with the saved originals in that case. The record remains available after rollback.

Ordinary layer validation runs before and after writing. Errors block the operation. Each replacement is atomic per file. If an observed write or validation failure occurs, the tool attempts to restore the previous bytes and refuses to overwrite concurrent edits. A process crash, storage failure or another writer can require manual recovery. Keep an independent backup. Run [the validator](./getting-started_en.md) separately with `--strict` to treat warnings as failures.
