#!/usr/bin/env python3
"""Replay a fixed regression offline, or summarize matched measurements from real sessions."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

from demo import ROOT, git, run
from context import unique_keys


def paired(rows: list) -> dict:
    """A pair ID identifies the same task, revision and client configuration in both runs."""
    variants = ("baseline", "aios")
    samples = {key: {} for key in variants}
    if not isinstance(rows, list) or not rows:
        raise ValueError("Provide a non-empty JSON array")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Expected measurement objects")
        key, mode = row.get("pair"), row.get("variant")
        if not isinstance(key, str) or not key.strip() or mode not in variants or key in samples[mode]:
            raise ValueError("Expected one baseline and one aios observation per unique pair")
        seconds = row.get("seconds")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Expected finite nonnegative seconds")
        for name in ("correct", "completed"):
            if type(row.get(name)) is not bool:
                raise ValueError(f"Expected a boolean for {name}")
        for name in ("repeated_errors", "corrections", "tokens"):
            if name == "tokens" and row.get(name) is None:
                continue
            if type(row.get(name)) is not int or not 0 <= row[name] < 2**53:
                raise ValueError(f"Expected a nonnegative integer for {name}")
        samples[mode][key] = row
    if samples["baseline"].keys() != samples["aios"].keys():
        raise ValueError("Pair IDs must match across both variants")
    result = {"mode": "paired", "pairs": len(samples["baseline"])}
    measured = all(row.get("tokens") is not None for row in rows)
    for mode, group in samples.items():
        values = group.values()
        result[mode] = {
            "median_seconds": statistics.median(row["seconds"] for row in values),
            "median_tokens": statistics.median(row["tokens"] for row in values) if measured else None,
            **{name: sum(row[name] for row in values)
               for name in ("correct", "completed", "corrections", "repeated_errors")},
        }
    return result


def replay(root: Path, html: Path | None = None, language: str = "zh") -> dict:
    """Compare trusting the last pass with checking the recorded inputs. No user code."""
    def cli(command, *args, code=0):
        return run(root, sys.executable, "-B", str(ROOT / "scripts/aios.py"),
                   command, "--target", ".", *args, code=code)

    git(root, "init", "-q")
    cli("init")
    (root / "pyproject.toml").write_text('[project]\nname = "cart"\nversion = "0.1.0"\n', encoding="utf-8")
    facts = root / "docs/ai/project.json"
    data = json.loads(facts.read_bytes())
    data["project"].update(name="cart", summary="Example cart total")
    data["quality_gates"] = ["Run the cart test before delivery"]
    data["commands"] = {"test": {"command": "python -B -E -s test_cart.py", "cwd": "."}}
    facts.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    source, test = root / "cart.py", root / "test_cart.py"
    good = "def total(price, qty): return price * qty\n"
    test_body = "from cart import total\nraise SystemExit(0 if total(6, 3) == 18 else 1)\n"
    source.write_text(good, encoding="utf-8")
    test.write_text(test_body, encoding="utf-8")
    git(root, "add", "--", source.name, test.name)
    git(root, "commit", "-qm", "Example: tested cart")
    # Run only this fixed fixture, independently of all command strings in project data.
    run(root, sys.executable, "-B", "-E", "-s", "test_cart.py")
    cli("handoff", "--task", "CART-7", "--summary", "Cart total verified",
        "--check", "python -B -E -s test_cart.py", "--result", "passed",
        "--file", source.name, "--file", test.name)
    cases = []

    def observe(name: str, expected_exit: int, expected_change: bool):
        run(root, sys.executable, "-B", "-E", "-s", "test_cart.py", code=expected_exit)
        evidence = json.loads(cli("resume", "--task", "CART-7", "--require-current",
                                  code=int(expected_change)))[0]["evidence"]
        status = evidence["status"]
        if status != ("changed" if expected_change else "unchanged"):
            raise ValueError("Unexpected change detection in " + name)
        cases.append({"case": name, "test_exit": expected_exit, "evidence": status,
                      "changed_files": evidence["changed_files"],
                      "history_only": evidence["result"] == "passed",
                      "checked": status == "unchanged" and evidence["result"] == "passed"})

    observe("baseline", 0, False)
    (root / "notes.md").write_text("Documentation only\n", encoding="utf-8")
    git(root, "add", "--", "notes.md", "pyproject.toml", ".gitignore", "AGENTS.md",
        ".agents/skills/project-memory/SKILL.md", "docs/ai")
    git(root, "commit", "-qm", "Example: unrelated change")
    observe("docs-only", 0, False)
    source.write_text(good.replace("*", "+"), encoding="utf-8")
    observe("local-change", 1, True)
    git(root, "add", "--", source.name)
    git(root, "commit", "-qm", "Example: introduce a regression")
    observe("logic-change", 1, True)
    if html is not None:
        report = json.loads(cli("doctor", "--task", "CART-7", "--format", "json",
                                "--html", str(html.absolute()), "--lang", language))
        if report["insights"]["handoff"]["status"] != "changed":
            raise ValueError("Missing regression in the example report")
    source.write_text(good, encoding="utf-8")
    observe("restored", 0, False)
    test.write_text(test_body.replace("18", "19"), encoding="utf-8")
    observe("test-change", 1, True)

    def counts(strategy: str):
        return {"reuse": sum(row[strategy] for row in cases),
                "false_reuse": sum(row[strategy] and row["test_exit"] != 0 for row in cases)}
    return {"mode": "fixture", "cases": cases, "history_only": counts("history_only"),
            "checked": counts("checked"), "model_runs": 0}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=Path, help="Summarize a JSON array of paired observations instead")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--html", type=Path, help="Create a standalone report at the logic-change step")
    parser.add_argument("--lang", choices=("zh", "en", "ja", "ru"), default="zh", help="HTML language")
    args = parser.parse_args()
    if args.pairs and args.html:
        parser.error("--html is for the fixture only")
    try:
        if args.pairs:
            results = paired(json.loads(args.pairs.read_text(encoding="utf-8-sig"),
                                        object_pairs_hook=unique_keys))
        else:
            with tempfile.TemporaryDirectory(prefix="aios-benchmark-") as tmp:
                results = replay(Path(tmp).resolve(), args.html, args.lang)
    except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError, RuntimeError,
            subprocess.SubprocessError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "Check Git, fixture or paired data")
    if args.format == "json":
        print(json.dumps(results, indent=2, allow_nan=False))
    elif args.pairs:
        print("Matched pairs:", results["pairs"])
        for name in ("baseline", "aios"):
            print(name, json.dumps(results[name]))
    else:
        print("CART-7   Actual test   Evidence      Changed inputs")
        for row in results["cases"]:
            print(f"{row['case']:14} {row['test_exit']:>3}     {row['evidence']:12}",
                  ", ".join(row["changed_files"]) or "-")
        print("Failed states accepted by trusting history:", results["history_only"]["false_reuse"])
        print("Failed states accepted after input checks:", results["checked"]["false_reuse"])
        print("Offline fixture only. No AI clients, time savings or token savings measured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
