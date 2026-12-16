# AI Project OS Repository Instructions

These instructions apply when an AI receives this repository to explain, recommend, or perform adoption in another project.

## Start here

- Read `README.md` and `docs/getting-started.md` in Chinese by default. Follow the language links for English (`_en.md`), Japanese (`_ja.md`) or Russian (`_ru.md`). Read only the preferred edition.
- Treat this repository as a portable adoption kit. Keep its reusable instructions free of project-specific names, private URLs, machine-specific paths, credentials, and historical facts.
- If the user only asks a question or requests a recommendation, do not modify their project.

## Adoption workflow

At the start of setup, check the user’s request, explicit project rules and the top-level `docs/ai/project.json` field `record_language`. If no record language is specified, ask once in the user’s language and wait for the answer before writing anything. Offer Chinese (`zh`, default), English (`en`), Japanese (`ja`) and Russian (`ru`). Use the selected `--lang` for both preview and initialization of a new project, including when running without a terminal.

Use the chosen language for new logs, memory, decisions and handoffs. Keep protocol fields, commands, quoted user text and historical records intact. In an existing project, add or change only `record_language` when the user requests a language setting. Never reinitialize to change it.

1. First inspect the target read-only: existing Git roots, submodules, ignored nested repositories, project instructions, `docs/ai/` in the target, ancestors and relevant children, working-tree state, and relevant commands.
   Run `python scripts/aios.py detect --target <project-root>` from the kit for candidate evidence. Verify the actual commands, product boundaries and native rules separately.
2. Distinguish the product/workspace boundary from code repository boundaries. For repositories belonging to one product under a common parent, prefer one collaboration layer versioned in that parent's own Git repository. Reuse an existing parent repository; if none exists, include establishing it in the adoption plan. Do not select a broad folder containing unrelated products.
3. Reuse an existing layer that covers the intended scope; do not initialize each child merely because it has its own Git root. Keep shared facts at the collaboration root and route to repository-specific facts and native documents. Recommend the smallest suitable adoption mode and explain why, what files it creates, what remains local, what is not supported, and how to rollback or remove the layer.
4. Decide safe, reversible details from evidence. If the target, authority boundary, Git topology, overwrite behavior, or another material choice is ambiguous, ask the user before writing.
5. Run `scripts/init_project_os.py --target <project-root> --dry-run` before initialization. Apply only within the confirmed target, then validate the generated layer, its own Git root, and version history. File generation or an empty Git repository is preparation, not completed version recording. Review and record the layer according to the project workflow; report any uncommitted records as pending. If the user already requested a parent Git repository, proceed within that confirmed scope without asking for the same authorization again.
6. If the existing entry is disconnected, preview `python scripts/aios.py bridge --tool codex --target <project-root>` before applying a pointer. For a protocol update, preview `upgrade` instead of forcing a template overwrite. Run `python scripts/aios.py doctor --target <project-root>`, then check one real task in the client. Report the actual failed checks, including any pending Git record.
7. Report implemented, verified, unverified, and user-decision items separately.

## Safety boundaries

- Do not convert repositories to Git submodules, move repositories, create a parent repository, rewrite Git history, or overwrite existing instructions unless the user explicitly requests that change.
- Do not install optional capabilities, enable MCP servers, perform external writes, or change production systems merely because they are available.
- Do not put absolute local paths, secrets, private endpoints, or environment-specific failures in portable files. Keep local-only facts in ignored project files.
- Do not claim that routes outside the initialized project root are supported; the current validator rejects them.
- A parent layer does not version child repositories or guarantee automatic discovery when an AI starts at a child Git root. Prefer opening the parent workspace; use explicit loading or a deliberately chosen thin pointer for child-only sessions, not a second full layer.
- For independent nested repositories, keep their directories out of the parent's index using root-anchored ignore entries. Inspect already tracked paths first; ignores do not untrack existing content. Stage only confirmed collaboration files, never capture child code or accidental Git links with a broad add. A remote or push requires its own requested scope.
- Existing child layers require evidence-preserving consolidation before removal. Never discard their facts, memories, capabilities, or native instructions as a side effect of parent initialization.

The complete human and AI usage contract is available in [中文](./docs/getting-started.md) | [English](./docs/getting-started_en.md) | [日本語](./docs/getting-started_ja.md) | [Русский](./docs/getting-started_ru.md).
