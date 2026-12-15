#!/usr/bin/env python3
"""Preview or add a short pointer to the project's existing collaboration layer."""

import argparse
from pathlib import Path

from _common import plain_target


ENTRY = ".agents/skills/project-memory/SKILL.md"
PATHS = {
    "codex": "AGENTS.md",
    "claude": "CLAUDE.md",
    "copilot": ".github/copilot-instructions.md",
    "cursor": ".cursor/rules/ai-project-os.mdc",
}
BEGIN = "<!-- ai-project-os:begin -->"
END = "<!-- ai-project-os:end -->"
CODEX_BLOCK = (
    f"{BEGIN}\nBefore project tasks read `{ENTRY}` and match `docs/ai/routes.json`. "
    f"Use the project's existing instructions and verification gates.\n{END}\n"
)


def has_managed_block(text: str, block: str, relative: str) -> bool:
    if BEGIN not in text and END not in text:
        return False
    if block in text.replace("\r\n", "\n") and text.count(BEGIN) == text.count(END) == 1:
        return True
    raise ValueError(f"Review the modified or incomplete pointer in {relative} manually")


def codex_connected(text: str) -> bool:
    return has_managed_block(text, CODEX_BLOCK, PATHS["codex"]) or ENTRY in text


def checked_path(root: Path, name: str) -> Path:
    return plain_target(root, Path(name))


def bridge(root: Path, tool: str, apply: bool) -> str:
    root = root.resolve(strict=True)
    for name in ("AGENTS.md", ENTRY, "docs/ai/routes.json", "docs/ai/project.json"):
        if not checked_path(root, name).is_file():
            raise ValueError(f"Missing {name}. Initialize the layer first.")
    relative = PATHS[tool]
    path = checked_path(root, relative)
    original = path.read_bytes() if path.exists() else None
    text = (original or b"").decode("utf-8-sig")
    if tool == "codex":
        block = CODEX_BLOCK
    else:
        entry = (root / "AGENTS.md").read_text(encoding="utf-8-sig")
        if not codex_connected(entry):
            raise ValueError("Connect AGENTS.md to project memory first with --tool codex")
        pointer = ("Read the repository root `AGENTS.md` before project tasks. "
                   "Follow its project-memory entry, task routes and verification gates. "
                   "Reuse context already loaded for the same task.")
        block = f"{BEGIN}\n{pointer}\n{END}\n"
    if tool == "cursor":
        block = "---\ndescription: Shared project instructions\nalwaysApply: true\n---\n\n" + block
    if has_managed_block(text, block, relative):
        return f"Already linked: {relative}"
    if tool == "codex" and ENTRY in text:
        return f"Already referenced: {relative}"
    if tool == "cursor" and original is not None:
        raise ValueError(f"Preserving existing rule {relative}. Merge the pointer manually.")
    newline = "\r\n" if "\r\n" in text else "\n"
    padding = "" if not original else ("\n" if text.endswith("\n") else "\n\n")
    suffix = (padding + block).replace("\n", newline).encode("utf-8")
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        if original is None:
            with path.open("xb") as stream:
                stream.write(suffix)
        else:
            with path.open("r+b") as stream:
                if stream.read() != original:
                    raise ValueError(f"{relative} changed during review. Retry.")
                stream.write(suffix)
    verb = "Linked" if apply else "Preview"
    return f"{verb}: {relative}\n{block}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--tool", required=True, choices=PATHS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    mode.add_argument("--apply", action="store_true", help="Write the reviewed pointer")
    args = parser.parse_args()
    try:
        print(bridge(args.target, args.tool, args.apply))
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
