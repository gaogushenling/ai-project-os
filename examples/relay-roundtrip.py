#!/usr/bin/env python3
"""Reproduce a handoff between the Python CLI and the Node.js reader, offline."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "aios.py"
READER = ROOT / "examples" / "read-relay.mjs"
PYTHON = (sys.executable, "-B", "-E", "-s", "-X", "utf8")
TASK = ("--task", "CART-7")
ROUTE = (*TASK, "--route", "verify")
GOOD = b"def total(price, qty): return price * qty\n"
TEST = b"from cart import total\nvalue = total(6, 3)\nprint(value)\nraise SystemExit(int(value != 18))\n"


def run(root, *args, data=b"", code=0):
    result = subprocess.run(args, cwd=root, input=data, capture_output=True, timeout=30)
    if result.returncode != code:
        raise RuntimeError(f"Expected exit {code}, got {result.returncode}: {result.stderr!r}")
    return result.stdout


def cli(root, command, *args, **kwargs):
    return run(root, *PYTHON, CLI, command, "--target", ".", *args, **kwargs)


def record(root, expected_total):
    # Only execute this fixed local test. Never run command strings from a packet.
    code = int(expected_total != 18)
    total = int(run(root, *PYTHON, "test_cart.py", code=code))
    if total != expected_total:
        raise ValueError(f"Unexpected cart total: {total}")
    cli(root, "handoff", *TASK, "--summary", f"Cart total {total}",
        "--file", "cart.py", "--file", "test_cart.py",
        "--check", "python -B -E -s -X utf8 test_cart.py",
        "--result", "failed" if code else "passed", "--next", "Review discounts")
    return {"exit": code, "total": total}


def replay(work):
    sender, receiver = work / "sender", work / "receiver"
    sender.mkdir()
    cli(sender, "init", "--lang", "en", "--dry-run")
    cli(sender, "init", "--lang", "en")
    (sender / "cart.py").write_bytes(GOOD)
    (sender / "test_cart.py").write_bytes(TEST)
    initial = record(sender, 18)
    original = cli(sender, "relay", *ROUTE, "--require-current")
    shutil.copytree(sender, receiver)
    rows = []

    def observe(step, expected, test=None):
        # Verify the original packet against local facts. Display only fresh local data.
        reject = int(step != "received")
        cli(receiver, "relay", *ROUTE, "--verify-stdin", data=original, code=reject)
        local = cli(receiver, "relay", *ROUTE, "--require-current", code=int(expected != "current"))
        view = json.loads(run(receiver, "node", READER, data=local))
        files = ["cart.py"] if expected == "changed" else []
        if (view["status"] != expected or view["task"] != "CART-7" or view["changed"] != files
                or view["routes"] != ["resume", "verify"] or view["next"] != "Review discounts"
                or "engineering_verification" not in view["gates"]):
            raise ValueError(f"Unexpected handoff at {step}")
        if test and view["summary"] != f"Cart total {test['total']}":
            raise ValueError(f"Wrong test summary at {step}")
        rows.append({"step": step, "test": test, "original_accepted": not reject,
                     "node_status": view["status"], "changed_files": view["changed"]})
        if step in ("local-edit", "retested"):
            # Keep the public reading exercise tied to the CLI. Omit commands, logs and hashes.
            packet = json.loads(local)
            rows[-1]["excerpt"] = {
                "task": packet["task"], "status": packet["status"],
                "report": {k: packet["report"][k] for k in ("result", "status", "changed_files", "source")},
            }
        return local

    observe("received", "current", initial)
    source = receiver / "cart.py"
    source.write_bytes(GOOD.replace(b"*", b"+"))
    observe("local-edit", "changed")
    observe("failure-recorded", "failed", record(receiver, 9))
    source.write_bytes(GOOD)
    observe("restored-before-retest", "changed")
    latest = observe("retested", "current", record(receiver, 18))
    cli(receiver, "relay", *ROUTE, "--verify-stdin", data=latest)
    return {"protocol": "ai-project-os/relay/v1", "model_runs": 0,
            "steps": rows, "latest_accepted": True}


if __name__ == "__main__":
    if not shutil.which("node"):
        sys.exit("This optional example needs Node.js on PATH.")
    with tempfile.TemporaryDirectory(prefix="aios-relay-") as tmp:
        print(json.dumps(replay(Path(tmp).resolve()), indent=2))
