# Working across repositories

[中文](./workspace.md) | **English** | [日本語](./workspace_ja.md) | [Русский](./workspace_ru.md)

## Upgrade an existing project

Replace `PROJECT` with the verified collaboration root. Run these read-only commands in the original checkout first.

```sh
python scripts/aios.py doctor --target PROJECT --deep
python scripts/aios.py portable-locks --target PROJECT --dry-run
python scripts/aios.py upgrade --target PROJECT --dry-run
```

### Read the health report

`doctor --deep` also checks handoff routes, inputs and approval gates. Missing required checks return 1. `mcp_local_artifact_locks` counts local artifact records with lock metadata. No binaries are read or services started. `catalog-unlisted` means the current catalog has no entry.

After verifying the original Skill and collection hashes, run `portable-locks --target PROJECT --apply` and review the diff. It keeps `content_sha256` and adds `portable_sha256` per Skill. Common UTF-8 text formats tolerate CRLF/LF conversion. Binary files, unknown extensions and handoff inputs still use raw bytes. Preview again after installing a Skill. If original bytes have changed, check the source in a trusted checkout.

The [upgrade guide](./upgrade_en.md) covers 1.0.0 templates and rollback. For two custom entries, preview with `--native --dry-run --diff`. After review, `--native --apply` appends pointers.

## Find a record in a long reference

Keep the existing `read` and `gates` in the `verify` route in `docs/ai/routes.json`. If partial reading is allowed, add an existing `docs/ai/notes.yaml` to `read` and add this field to the route.

```json
{"lookup": ["docs/ai/notes.yaml"]}
```

```sh
python scripts/aios.py focus --target PROJECT --route resume --route verify --query timeout
```

`focus` scans local files and reports fingerprints, ranges and counts only. `ranges` are one-based and inclusive. Search terms are case-insensitive literals. It recognizes Markdown # headings and YAML top-level keys with `- id:` records indented two spaces. An unmatched term or missing outline falls back to the entire file. A full read on any selected route wins. Entries, the memory index, gates and approvals stay intact. Check complete applicable rules before a retry.

`total_bytes` and `selected_bytes` count original bytes. `estimated_tokens` assumes four bytes per token. For optional local counts, provision `tiktoken`, point `TIKTOKEN_CACHE_DIR` at its verified, preloaded vocabulary and add `--tokenizer o200k_base`. Whole files and selected ranges are counted separately. Conversation, tool overhead, cache usage and billing are outside this measurement.

## Check repository ownership

List `{"path":"."}` and actual children such as `{"path":"api"}` in `docs/ai/project.json` under `repositories`. Add `--file api/README.md` below to check a child file. Only declared roots and ancestors of selected paths are inspected. Invalid or undeclared Git boundaries block the check. HEAD and the working file digest are separate observations. Neither proves a file was committed.

```sh
python scripts/aios.py workspace --target PROJECT --route verify
python scripts/aios.py memory --target PROJECT --review --format json
```

Use `scope` to separate projects, `decision_key` for decisions and `failure_key` for recurring incidents. Without a decision key, the entire trigger set is compared. `trigger_overlaps` flags partial overlaps only. Review `conflicts`, `recurring_failures` and `stale_candidates` against the original evidence. Review never merges, deletes or renews entries.
