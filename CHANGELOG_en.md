# Release notes

[中文](./CHANGELOG.md) | **English** | [日本語](./CHANGELOG_ja.md) | [Русский](./CHANGELOG_ru.md)

## 0.2.0

Try `python scripts/aios.py demo` in a fresh checkout with Git and Python 3.11+. No dependencies to install. The original script entry points remain available.

- [Discover and verify](./docs/adoption_en.md) project evidence, entry links, ownership and committed records. Start with `detect` and `doctor`.
- [Share one layer](./docs/tools_en.md) through opt-in pointers for Codex, Claude Code, Cursor and GitHub Copilot. Existing instructions are preserved.
- [Inspect context and memory](./docs/maintenance_en.md) by task. Review stale, duplicate and potentially conflicting records. Preview archival or restore by exact ID.
- Hand work off with an acceptance check and evidence. Small tasks can stay with one owner. Larger tasks retain independent checks and a single integrator.
- [Preview an upgrade](./docs/upgrade_en.md) from `be6078b`. Review changes to both protocol files and keep a local recovery ID. State and custom routes stay in the project.

### Compatibility

The data schema stays at version 1. Projects with an unknown protocol baseline need manual comparison. Client-specific loading requires verification in that client. The [offline examples](./examples/README_en.md) exercise local setup without claiming model performance.
