#!/usr/bin/env python3
"""Replay evidence checks against four pinned AI Project OS revisions, entirely offline."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__:
    from .demo import ROOT, git, run
else:
    from demo import ROOT, git, run

REVISIONS = (
    "142461c97736e568fb1f7d0ad8dad2862a5564ca",
    "ac65e31e0cdbb1f59800bd5488a5f2e96cdd285a",
    "8f714ec807963826b198e870ebf53ed8861274b6",
    "56494f0aa944655ba1a50c7146c83a84d4aef3d6",
)
CATALOG = "references/recommended-integrations.json"
MEMORY = "assets/project-os/docs/ai/memory.json"
INPUTS = {"superpowers-impacts": CATALOG, "memory-required": MEMORY, "memory-optional": MEMORY}
HISTORY_HELP = (
    "The pinned public Git objects are unavailable. Use a full clone of "
    "https://github.com/gaogushenling/ai-project-os.git. For a shallow clone, "
    "check the origin URL before running git fetch --unshallow origin. "
    "The replay never fetches history. For a ZIP download, try the offline cart "
    "example with python scripts/aios.py benchmark instead."
)


def snapshot(repo: Path, revision: str) -> dict[str, bytes]:
    """Read literal blobs only. Ignore replacement refs, inherited Git targets and lazy fetch."""
    if not (repo / ".git").exists():
        raise ValueError(HISTORY_HELP)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    blobs = {}
    for name in (CATALOG, MEMORY):
        blob = subprocess.run(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{revision}:{name}"],
            env=env, cwd=repo, capture_output=True, stdin=subprocess.DEVNULL, timeout=15,
        )
        if blob.returncode:
            raise ValueError(HISTORY_HELP)
        blobs[name] = blob.stdout
    return blobs


def fields(blobs: dict[str, bytes]) -> dict[str, list[str]]:
    catalog = json.loads(blobs[CATALOG])
    rules = json.loads(blobs[MEMORY])["entry_contract"]
    project, = [p for p in catalog["skill_projects"] if p["id"] == "superpowers"]
    return {
        "superpowers-impacts": project["impacts"],
        "memory-required": rules["required"],
        "memory-optional": rules["optional"],
    }


def replay(repo: Path = ROOT) -> dict:
    """Use the current CLI on disposable copies. Historical JSON is always treated as data."""
    with tempfile.TemporaryDirectory(prefix="aios-history-") as tmp:
        root = Path(tmp).resolve()

        def cli(*args, code=0):
            return run(root, sys.executable, "-B", str(ROOT / "scripts/aios.py"), *args,
                       "--target", ".", code=code)

        baseline = snapshot(repo, REVISIONS[0])
        expected = fields(baseline)
        git(root, "init", "-q")
        cli("init")
        for name, data in baseline.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for task, name in INPUTS.items():
            cli("handoff", "--task", task, "--summary", "Baseline " + ", ".join(expected[task]),
                "--check", "Compare the ordered JSON list with the baseline",
                "--file", name, "--result", "passed")

        cases = []
        for revision in REVISIONS[1:]:
            current = snapshot(repo, revision)
            actual = fields(current)
            for name, data in current.items():
                (root / name).write_bytes(data)
            for task, name in INPUTS.items():
                changed = current[name] != baseline[name]
                output = cli("resume", "--task", task, "--require-current", code=int(changed))
                evidence = json.loads(output)[0]["evidence"]
                if (evidence["result"] != "passed"
                        or evidence["status"] != ("changed" if changed else "unchanged")
                        or evidence["changed_files"] != ([name] if changed else [])):
                    raise ValueError(f"Unexpected evidence for {revision[:7]} {task}")
                cases.append({
                    "revision": revision, "task": task, "observed": actual[task],
                    "still_true": actual[task] == expected[task],
                    "history_only": evidence["result"] == "passed",
                    "revision_only": revision == REVISIONS[0],
                    "checked": evidence["status"] == "unchanged" and evidence["result"] == "passed",
                })

    def score(mode: str) -> dict:
        return {
            "reuse": sum(row[mode] for row in cases),
            "false_reuse": sum(row[mode] and not row["still_true"] for row in cases),
            "recheck_still_true": sum(not row[mode] and row["still_true"] for row in cases),
        }

    return {"mode": "public-history", "baseline": REVISIONS[0], "files": INPUTS,
            "expected": expected, "cases": cases, "model_runs": 0,
            "scores": {mode: score(mode) for mode in ("history_only", "revision_only", "checked")}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = replay()
    except (OSError, subprocess.SubprocessError):
        parser.error("Check Git availability, read access and the temporary directory.")
    except (ValueError, IndexError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    if args.format == "json":
        print(json.dumps(report, indent=2))
        return 0
    print("AI Project OS  /  public Git history  /  baseline", report["baseline"][:7])
    print("Commit   Claim                 JSON list     File check")
    for row in report["cases"]:
        fact = "same" if row["still_true"] else "different"
        action = "reuse" if row["checked"] else "recheck"
        print(f"{row['revision'][:7]}  {row['task']:20}  {fact:12}  {action}")
    print("\nStrategy           Reused   False reuse   Rechecks of true claims")
    for mode, score in report["scores"].items():
        print(f"{mode:18} {score['reuse']:6} {score['false_reuse']:13} {score['recheck_still_true']:26}")
    print("Three ordered lists in two JSON files. No model, time or token measurements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
