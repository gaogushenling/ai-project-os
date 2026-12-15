#!/usr/bin/env python3
"""Exercise three real adoption paths in temporary Git repositories, entirely offline."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = ("single-repository", "multi-repository", "existing-project")


def run(root: Path, *args: str, code: int = 0) -> str:
    # Do not let a Git hook's inherited index, worktree or configuration target a real project.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_TERMINAL_PROMPT="0", PYTHONUTF8="1")
    p = subprocess.run(args, cwd=root, env=env, text=True, encoding="utf-8",
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    if p.returncode != code:
        raise ValueError(f"Expected exit {code}, got {p.returncode}. {p.stderr or p.stdout}")
    return p.stdout


def git(root: Path, *args: str) -> str:
    return run(root, "git", "-c", "user.name=Example", "-c", "user.email=demo@example.invalid",
               "-c", "core.autocrlf=false", *args)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def exercise(case: str, *, packet: bool = False) -> dict:
    with tempfile.TemporaryDirectory(prefix="ai-project-os-") as tmp:
        root = Path(tmp).resolve()
        source = ROOT / "examples" / case

        def cli(name, *args, code=0):
            return run(root, sys.executable, "-B", str(ROOT / "scripts/aios.py"),
                       name, "--target", ".", *args, code=code)

        def report(name, *args, code=0):
            return json.loads(cli(name, "--format", "json", *args, code=code))

        git(root, "init", "-q")
        children = case == "multi-repository"
        if children:
            (root / ".gitignore").write_text("/web/\n/api/\n", encoding="utf-8")
            for folder, manifest in (("web", "package.json"), ("api", "pom.xml")):
                repo = root / folder
                repo.mkdir()
                git(repo, "init", "-q")
                (repo / manifest).write_bytes((source / folder / manifest).read_bytes())
                git(repo, "add", "--", manifest)
                git(repo, "commit", "-qm", "Example component")
        else:
            name = "pyproject.toml" if case == "single-repository" else "package.json"
            (root / name).write_bytes((source / name).read_bytes())
            if case == "existing-project":
                (root / "AGENTS.md").write_bytes((source / "AGENTS.md.example").read_bytes())

        native = (root / "AGENTS.md").read_bytes() if (root / "AGENTS.md").exists() else None
        found = report("detect")
        if children:
            detected = {repo["path"] for repo in found["repositories"]}
            check({"api", "web"}.issubset(detected), "Child repository detection failed")
        cli("init", "--dry-run")
        check(not (root / "docs").exists(), "Preview wrote files")
        cli("init", "--date", "2026-01-01")
        facts = root / "docs/ai/project.json"
        data = json.loads(facts.read_bytes())
        data["project"].update(name=case, summary="Offline handoff exercise for a maintainer")
        data["quality_gates"] = ["Retrieve the exact handoff for DEMO-7 and check its evidence"]
        data["commands"] = {}  # A fixture with no executable application code.
        if children:
            data["repositories"] = [{"path": name, "role": name} for name in ("api", "web")]
        facts.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        before = report("doctor", code=1)
        if native:
            check((root / "AGENTS.md").read_bytes() == native, "Existing rules changed")
            check(before["checks"]["entry"]["status"] == "unconfirmed", "Unlinked entry missed")
            cli("bridge", "--tool", "codex", "--apply")
            check((root / "AGENTS.md").read_bytes().startswith(native), "Existing rules lost")

        plan = report("context", "--task", "resume and test DEMO-7")
        check({"resume", "verify"}.issubset(plan["routes"]), "Lost the verification route")
        cli("validate", "--strict")
        log = root / "docs/ai/logs/2026-01-01.md"
        with log.open("a", encoding="utf-8") as stream:
            stream.write("\n- [handoff:DEMO-7] validated | demo | strict exit 0 | check Git records\n")
            stream.write("- [handoff:DEMO-70] unrelated\n")
        git(root, "add", "--", ".gitignore", "AGENTS.md", ".agents/skills/project-memory/SKILL.md",
            "docs/ai/project.json", "docs/ai/routes.json", "docs/ai/memory.json",
            "docs/ai/capabilities.json", "docs/ai/capabilities.lock.json", "docs/ai/logs/2026-01-01.md")
        git(root, "commit", "-qm", "Record collaboration files in the disposable project")
        check(not git(root, "ls-files", "--", "api", "web"), "Unexpected child paths in index")
        found_handoff = json.loads(cli("resume", "--task", "DEMO-7"))
        check(len(found_handoff) == 1 and "strict exit 0" in found_handoff[0]["summary"],
              "Handoff evidence missing or ambiguous")
        cli("validate", "--strict")
        cli("handoff", "--task", "DEMO-7", "--check", "validate --strict", "--result", "passed",
            "--summary", "Validated the project layer", "--why", "Keep shared facts in one place",
            "--file", "AGENTS.md", "--file", "docs/ai/routes.json", "--file", "docs/ai/project.json",
            "--next", "Check the client entry in a fresh session")
        relay = json.loads(cli("relay", "--task", "DEMO-7", "--route", "verify", "--require-current"))
        check(relay["status"] == "current" and "engineering_verification" in relay["gates"],
              "Relay lost current evidence or verification gates")
        if packet:
            return relay
        git(root, "add", "--", "docs/ai/logs")
        git(root, "commit", "-qm", "Record the latest check in the disposable project")
        after = report("doctor")
        check(after["status"] == "ready", "Incomplete adoption")
        return {"scenario": case, "before": before["status"], "after": after["status"],
                "handoff": "DEMO-7", "relay": relay["status"], "routes": plan["routes"], "context_bytes": plan["total_bytes"],
                "repositories": len(found["repositories"]), "entry_before": before["checks"]["entry"]["status"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=CASES, help="Run one example (default: all three)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--packet", action="store_true",
                        help="Print a real v1 packet from one temporary scenario (default: single repository)")
    args = parser.parse_args()
    try:
        if args.packet:
            print(json.dumps(exercise(args.scenario or CASES[0], packet=True)))
            return
        reports = [exercise(case) for case in ((args.scenario,) if args.scenario else CASES)]
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
    if args.format == "json":
        print(json.dumps(reports, indent=2))
    else:
        print("AI Project OS  /  offline demo")
        for r in reports:
            print(f"{r['scenario']:20} {r['before']} -> {r['after']}   "
                  f"{r['handoff']} ({r['relay']})   {' + '.join(r['routes'])}   {r['context_bytes']} bytes")
        print("Verified local files and Git records. Temporary projects removed.")


if __name__ == "__main__":
    main()
