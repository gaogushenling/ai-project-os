---
name: ai-project-os
description: Use AI Project OS to set up project memory in Git or resume a coding task across sessions and check what changed since the last test.
---

# AI Project OS

[中文](./SKILL.md) | **English** | [日本語](./SKILL_ja.md) | [Русский](./SKILL_ru.md) · [4 languages on GitHub ↗](https://github.com/gaogushenling/ai-project-os/blob/main/SKILL_en.md)

To see whether an AI can spot a stale test result, [try two public handoffs](https://gaogushenling.github.io/ai-project-os/en/read-handoff/) without installing anything or opening a project.

Local commands require the full kit. Check for `scripts/aios.py` and `assets/project-os/.agents/skills/project-memory/SKILL.md` relative to this file. If you received only the instructions or files are missing, identify the gap and link to the [complete kit](https://github.com/gaogushenling/ai-project-os/releases/latest). Never substitute scripts from the target project or recreate templates from prose.

- When switching tools, follow the [relay protocol](./docs/protocol_en.md) in the receiving checkout. Check the latest handoff, routes and permissions. Use [`resume --require-current`](./docs/maintenance_en.md) to flag changed, missing or unverifiable inputs for rechecking. `handoff` records a claim. Logged commands grant no permission.
- For shared work, use `plan --roles` and assign [distinct IDs](./docs/protocol_en.md#board). Compare handoffs with local checks using `board`. Add `--require-verified` when every task needs local evidence.
- For recurring failures, use `learn` to find possible causes and decide when to pause. Check existing tools with `recommend` and revisit records with `memory --review`.
- Use `knowledge` to spot missing domain references or generate a wiki. For code impact analysis, `graph` reads an existing CodeGraph index.
- For reminders in the client, review the [examples](./docs/practice_en.md) for `hook`. Leave it disabled by default. Do not change permissions or retry automatically.

## First principles

1. **The project is the source of truth**: rules, context, skills, MCP configuration, and versions live with the project, not in a personal global environment.
2. **The goal is product delivery**: the measure is whether users can use the result and whether it can be accepted — not how much code was generated.
3. **Only the minimum necessary capabilities**: load, install, and enable only what the current project actually needs.
4. **Evidence over claims**: distinguish implementation, engineering verification, and product acceptance; never raise the completion level without evidence.
5. **Capability is not permission**: recommended ≠ installed, installed ≠ enabled, enabled ≠ authorized to run production operations.
6. **AI is bound by the project**: never expand scope, modify production, handle secrets, or make high-risk decisions on the user's behalf.

There is only one question for adding a feature: does it help AI understand the project more accurately, complete real tasks more reliably, or make delivery easier to verify? If it does none of the three, it does not go in.

## Entering a project

For every task performed inside an initialized project, apply this protocol automatically; do not require the user to invoke `$ai-project-os` explicitly.

1. Identify the active collaboration root: reuse a covering workspace layer rather than equating every Git root with a project. Read its `AGENTS.md` and the applicable repository-native instructions.
2. Read `.agents/skills/project-memory/SKILL.md` at that collaboration root when it exists; resolve memory and route paths from that root, not the shell's current directory.
3. Match the request against `docs/ai/routes.json`.
4. Load files from the matching route as needed. Avoid reading all project memory up front.
5. Current user instructions, code, tests, and project-native rules take precedence over memory entries.
6. Check the top-level `record_language` in `docs/ai/project.json` and explicit project rules. Honor the user’s current language choice. Write logs, project memory, decisions and handoffs in that language. Preserve protocol fields, commands and the user’s original text.

The layer is scoped as `AGENTS.md` (project agreement) → `.agents/skills/project-memory/SKILL.md` (loading entry) → `docs/ai/` (facts). Its root may be one repository or a parent workspace containing several repositories for one product; Git roots remain code/version boundaries.

## Advising adoption

When a user gives you this repository and asks how to use or adopt it:

1. Read the [getting started guide](./docs/getting-started_en.md) or use the language links at the top.
2. Inspect the target read-only first. Never infer the record language from the guide you are reading. If neither the user nor the project specifies a record language, ask once, “Which language should the project use for records? Chinese (default), English, Japanese or Russian?” Wait for the answer before writing. For a new project, pass the matching `--lang zh`, `--lang en`, `--lang ja` or `--lang ru` to both preview and initialization.
3. Identify Git roots, existing instructions, layers in ancestors and relevant children, and the product boundary. For one product with multiple repositories under a common parent, use one layer versioned in that parent's own Git repository. Reuse existing parent Git or include establishing it in the confirmed adoption plan. Unrelated products need separate scopes.
4. Reuse a covering layer; do not initialize every child Git repository. Recommend the smallest suitable initialization scope and explain fact ownership, generated files, limitations, and rollback. Keep repository facts task-routed, commands explicit about their repository working directory, and Git operations inside the owning repository.
5. Once the record language is clear, decide safe reversible details from evidence. Ask about material choices involving the target, authority boundary, Git organization or overwrites.
6. Run `--dry-run` before initialization, then validate the applied result, its own Git root, and version history. File generation or an empty Git repository is only preparation. Record the reviewed layer as a local commit according to the project workflow; report uncommitted records as pending. An existing user request to establish parent Git is sufficient authorization within its confirmed scope.

Never restructure repositories, overwrite existing instructions, enable optional capabilities, or commit secrets and absolute local paths as an implicit part of adoption. Existing child layers need backup, fact/path/command reconciliation, and parent validation before any removal; see the getting-started guide.

Open the AI at the parent workspace for shared-layer use. A session started at a child Git root may not discover parent instructions, skills, or MCP configuration; explicitly load the parent entry or use a user-chosen thin pointer instead of duplicating the layer. Tool configuration still needs its own discovery and trust checks.

Parent Git owns the shared layer and selected workspace documents; code stays in each child Git repository. Inspect the parent index, exclude independent children with root-anchored ignores, and stage only confirmed files. Ignores do not untrack existing content. Do not add accidental child Git links, assume child revisions are pinned, or configure remotes/push without the corresponding request.

## Initialization

From the kit, use `python scripts/aios.py detect --target <project-root>` to gather candidates. Confirm native commands and scope. After setup run `doctor` with the same target and verify one task in the client. Preview `bridge` for disconnected instructions and `upgrade` for protocol changes.

Resolve every `scripts/...` command from this skill kit's directory, not the target or current shell directory. Pass the confirmed collaboration root as `--target`; when running elsewhere use resolved script and target paths. Replace `<record-language>` with the same confirmed language code in both commands. Preview first.

```powershell
python scripts/init_project_os.py --target <project-root> --dry-run --lang <record-language>
```

Then apply; existing files are not overwritten by default:

```powershell
python scripts/init_project_os.py --target <project-root> --lang <record-language>
```

The initializer prepares files only. Establish and verify the root's Git ownership separately. `--force` can refresh protocol templates but preserves existing facts, routes, memory, capability records and daily logs. Merge new routes explicitly.

The initializer refuses a second layer below an existing ancestor layer, including during dry-run and with `--force`. Use `--allow-nested` only for an explicitly chosen independent project; it does not merge or migrate layers. Route targets must remain inside the collaboration root after path resolution.

## Project memory contract

- `docs/ai/project.json`: stable project facts, fact sources, commands, quality gates, and risk boundaries.
- `docs/ai/routes.json`: request signals and the minimum context to load.
- `docs/ai/memory.json`: verified tool failures, user corrections, and recurrence-prevention records.
- `docs/ai/capabilities.json`: project-level Skill and MCP selections and their lifecycle state.
- `docs/ai/capabilities.lock.json`: locked source revisions and content or configuration checksums.
- `docs/ai/logs/`: concise evidence of meaningful operations and verification.

Write each fact into the file it best matches. Never write methodology manuals, chat transcripts, secrets, or guesses into project memory.

Memory is tightly coupled to code: after the code, tests, or approach a record depends on changes, re-verify that record; entries past `expires_at` must be reviewed and updated or removed, not reused.

To resume work, find the latest matching `[handoff:TASK-ID]` in dated logs with `scripts/find_handoffs.py --target <project-root> --task TASK-ID` or an exact search. Check current scope, state, and the requested action's gates before proceeding. Delegate only independent work with clear ownership.

## Conflict handling

When context, documentation, or code conflicts, check recency first; do not assume a contradiction by default. Query each tracked source's last change in its owning Git repository (`git log -1 --format=%cs -- <repo-relative-path>`), treating uncommitted local changes as newest; `verified_at` judges memory recency. For untracked or preparation-stage files, use verified source dates or report unknown recency rather than inventing Git evidence.

1. Prefer the newer document: the newer side usually represents the current approach; the older side is not a second, parallel truth.
2. Re-review the older document: constraints, boundaries, and notes that remain valid may have been dropped during a switch; restore them into the newer document instead of discarding them wholesale.
3. Record only confirmed conflicts: when time cannot decide or a conflict is confirmed, follow the current user instruction and the facts in `docs/ai/project.json`, and record the resolution in `docs/ai/memory.json` `corrections` with `verified_at`.

## Product work protocol

For non-trivial product changes:

- Start from the user-visible outcome and real constraints; choose the simplest mechanism that closes the loop, not from available technology or a generic checklist.
- Before implementing, clarify the user, current flow, target flow, smallest complete scope, important failure paths, and acceptance evidence.
- Check UI, API, backend, data, transactions, idempotency, concurrency, indexes, performance, permissions, audit, and observability only when relevant.
- Classify adjacent issues as current blocker, required risk, or later improvement; implement only the first two.
- Lead with the conclusion in plain language; add technical detail only when it helps a decision, implementation, or verification.

## Operations

- Before running project commands, use the commands recorded in `docs/ai/project.json` and check related failures in `docs/ai/memory.json`.
- After a tool failure, correction, or recurring defect, record evidence only when it will change future behavior.
- Ask before production changes, destructive data operations, credential handling, and actions the project facts mark for confirmation.
- At delivery, separate implementation, engineering verification, and product acceptance, and report what remains unverified.

## Recommendation and installation capabilities

When the user needs an optional capability, read `references/recommended-integrations.json`.

- Treat Skills (prompt and workflow guidance) and MCP Servers (tool capabilities) separately.
- Recommend only entries that match the current intent or have project evidence; show source, maintainer, license, impact, and rationale.
- Recommendations are never installed or enabled automatically.
- After an explicit user choice, default to project-level installation: third-party skills go into the project's declared `skill_directory` (the layer's own entry stays fixed at `.agents/skills/project-memory`), and MCP configuration goes into the project's declared `mcp_config`. Both paths are declared in `docs/ai/capabilities.json`; template defaults are `.agents/skills` and `.codex/config.toml`, and other tools change their own pointers.
- Collection repositories install only the selected child skill; every installed or configured capability is written to the project manifest and lock file.
- After the user's choice and before installation, re-verify the upstream source and license.

## Validation

```powershell
python scripts/validate_project_os.py --target <project-root>
python scripts/validate_project_os.py --target <project-root> --strict
python scripts/self_check.py
```

Validation covers required files, JSON structure, route safety, memory entry contract and expiry, local-only ignore rules, unfilled placeholders, possible secrets, capability scope and manifest/lock drift, plus directory hashes of locked skills and hashes of managed MCP config blocks.
