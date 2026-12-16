#!/usr/bin/env python3
"""Rebuild a local verification plan from a fresh handoff. Never execute a recorded command."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

if __package__:
    from ._common import report_language
    from . import capture, observations, plan, preflight, relay, workspace
else:
    from _common import report_language
    import capture
    import observations
    import plan
    import preflight
    import relay
    import workspace


def usable_state(row: dict, head: str, review_tree: bool) -> str:
    """A failed check blocks even in a modified tree. A pass there is an observation only."""
    if row["end_head"] != head:
        return "pending"
    if row["result"] == "passed" and (review_tree or row["dirty"] or row["end_dirty"]):
        return "pending"
    return row["result"]


def check_history(check_id: str, records: list[dict], bind: str, head: str,
                  *, review_tree: bool = False) -> dict:
    """The newest attempt wins even if stale. Never pick an older green result."""
    latest = None
    attempts = recovered = regressions = retries = 0
    previous = None
    for row in records:
        if row["check"] != check_id:
            continue
        latest = row
        if row["bind"] != bind or row["head"] != head:
            previous = None
            continue
        attempts += 1
        state = usable_state(row, head, review_tree)
        recovered += int(previous == "failed" and state == "passed")
        regressions += int(previous == "passed" and state == "failed")
        retries += int(previous == state == "failed")
        previous = state
    result = previous or ("stale" if latest else "missing")
    return {"id": check_id, "state": result, "attempts": attempts,
            "recovered": recovered, "regressions": regressions, "retries": retries,
            "observed_result": latest["result"] if previous else None,
            "duration_ms": latest["duration_ms"] if previous else None,
            "evidence": latest["evidence"] if previous else None}


def decision(report: dict) -> tuple[str, str]:
    states = {item["state"] for item in report["checks"]}
    if report["preflight"] == "stop":
        return "stop", "resolve_preconditions"
    if report["relay"] != "current":
        return "incomplete", "refresh_handoff"
    if "failed" in states:
        return "stop", "repair_check"
    if report["preflight"] == "review":
        return "review", "review_preconditions"
    if report["dirty"]:
        return "review", "review_workspace"
    if states != {"passed"}:
        return "incomplete", "run_checks"
    if report["requires_confirmation"]:
        return "review", "confirm_scope"
    return "verified", "inspect_result"


def journal(root):
    lock = root / capture.LOCK
    if lock.exists() or lock.is_symlink():
        raise ValueError("An execution is in progress")
    rows = capture.load(root)
    if lock.exists() or lock.is_symlink():
        raise ValueError("An execution is in progress")
    return rows


def review(root: Path, task: str, routes: list[str], *, action="change", risks=None, conditions=None,
           expected_scope=None):
    """Build from locally known paths and gates. An external claim cannot supply a passing status."""
    root = root.resolve(strict=True)
    observations._identifier(task)
    packet = relay.packet(root, task, routes, 4000)
    if len(relay.canonical(packet)) >= relay.MAX_PACKET - 2:
        raise ValueError("Oversized packet")
    env = capture.state(root)
    handoff = packet["report"] or {}
    inputs = handoff.get("files", {})
    matched = set(inputs).difference(handoff.get("changed_files", ()), handoff.get("unavailable_files", ()))
    # A handoff can be absent. Report this explicitly without fabricating an empty plan.
    # Resolve ownership separately from file hashes. An ignored nested repository
    # can move without changing the parent's Git status or the chosen file.
    owners, workspace_open = {}, False
    if inputs and packet["status"] == "current":
        selected = workspace.inspect_workspace(root, files=list(inputs), selected_only=True)
        workspace_open |= selected["status"] != "ok"
        for entry in selected["files"]:
            repo = entry["repository"]
            if not repo or not entry["declared"] or entry["sha256"] != inputs[entry["path"]]:
                workspace_open = True
            elif repo not in owners:
                info = capture.state(root / repo)
                owners[repo] = info
                workspace_open |= info["dirty"] or info["head"] != entry["head"]
        workspace_open |= len(inputs) != len(selected["files"])
    if inputs:
        requested = {"task": task, "paths": list(inputs), "action": action, "risks": risks or [],
                     "repositories": max(len(owners), 1), "input_sha256": plan.digest(inputs)}
        proposal = plan.build(requested)
    else:
        proposal = {"checks": [], "level": "standard", "plan_sha256": None, "requires_confirmation": True,
                    "risks": [], "resources": {}}
    condition_state = "not_provided"
    if conditions is not None:
        result = preflight.evaluate(conditions)
        condition_state = result["status"]
        if expected_scope is not None and list(expected_scope) != [conditions[k] for k in preflight.SCOPE]:
            raise ValueError("Scope mismatch")
        if (not expected_scope or result["as_of"] != datetime.now(timezone.utc).date().isoformat()) and condition_state != "stop":
            condition_state = "review"
    # Preserve the actual routing order and all selected inputs. Changes to context,
    # decisions, cited evidence, rules, assumptions or HEAD need new evidence.
    review_tree = env["dirty"] or workspace_open
    bind = plan.digest(["ai-project-os/feedback/v1", env["head"], proposal["plan_sha256"],
                        packet, owners, review_tree, conditions, condition_state])
    key = observations.task_key(task)
    rows = [r for r in journal(root) if observations.task_key(r["task"]) == key]
    checks = [dict(check_history(check["id"], rows, bind, env["head"], review_tree=review_tree),
                   expect=check["expect"])
              for check in proposal["checks"]]
    # Unplanned diagnostics cannot substitute for named checks or conceal
    # failure. Count unresolved ones without exposing local names.
    known = {item["id"] for item in checks}
    extra = {}
    for row in rows:
        if row["check"] in known or row["formal"]:
            continue
        if row["bind"] == bind and row["head"] == env["head"]:
            extra[row["check"]] = usable_state(row, env["head"], review_tree)
        elif row["check"] in extra:
            extra[row["check"]] = "pending"
    # A separate formal failure/pending verdict must not disappear behind passing partial checks.
    formal = next((r for r in reversed(rows) if r["formal"]), None)
    verdict = usable_state(formal, env["head"], review_tree) if formal else None
    if formal and (formal["bind"] != bind or formal["head"] != env["head"]):
        verdict = "stale"
    report = {
        "schema_version": 1, "demo": False, "bind": bind, "level": proposal["level"],
        "input_count": len(inputs), "matched_inputs": len(matched),
        "relay": packet["status"], "gates": len(packet["gates"]), "preflight": condition_state,
        "requires_confirmation": packet["requires_confirmation"] or proposal["requires_confirmation"],
        "repositories": len(owners), "extra": {k: list(extra.values()).count(k) for k in ("failed", "pending")},
        "authorized": False, "dirty": review_tree, "risks": proposal["risks"],
        "resources": proposal["resources"], "checks": checks, "formal": verdict,
        "recovered": sum(item["recovered"] for item in checks),
        "regressions": sum(item["regressions"] for item in checks),
    }
    report["status"], report["next_step"] = decision(report)
    if report["status"] != "stop" and packet["status"] == "current":
        if verdict == "failed" or report["extra"]["failed"]:
            report["status"], report["next_step"] = "stop", "repair_check"
        elif (verdict in ("stale", "pending") or report["extra"]["pending"]) and report["status"] == "verified":
            report["status"], report["next_step"] = "incomplete", "run_checks"
    if capture.state(root) != env or any(capture.state(root / repo) != info for repo, info in owners.items()):
        raise ValueError("Workspace changed during review")
    if rows != [r for r in journal(root) if observations.task_key(r["task"]) == key]:
        raise ValueError("Concurrent check")
    return report


def example():
    """Self-contained illustration. No observations are read or persisted."""
    scenario = plan.build({"task": "EXAMPLE-7", "paths": ["ui/Form.vue"], "action": "fix",
                           "risks": ["boundary"]}, demo=True)
    binding = scenario["plan_sha256"]
    head = "a" * 40
    history = [
        dict(check=key, result=value, bind=binding, head=head, end_head=head,
             dirty=False, end_dirty=False, duration_ms=ms, evidence=plan.digest([key, value, ms]))
        for key, value, ms in (("native", "passed", 750), ("focused", "failed", 510),
                               ("focused", "passed", 525), ("boundary", "passed", 850),
                               ("ui", "passed", 1290), ("ui", "failed", 1010))
    ]
    checks = [dict(check_history(c["id"], history, binding, head), expect=c["expect"])
              for c in scenario["checks"]]
    result = {"schema_version": 1, "demo": True, "bind": binding, "level": scenario["level"],
              "input_count": 1, "matched_inputs": 1,
              "preflight": "ready", "relay": "current", "gates": 4, "dirty": False, "checks": checks,
              "resources": scenario["resources"], "risks": scenario["risks"], "formal": None,
              "recovered": sum(c["recovered"] for c in checks),
              "regressions": sum(c["regressions"] for c in checks),
              "authorized": False, "requires_confirmation": False}
    result["status"], result["next_step"] = decision(result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--task", help="Current task key, supplied independently")
    parser.add_argument("--route", action="append", help="Repeat for each action, keeping native gates")
    parser.add_argument("--risk", action="append", choices=sorted(plan.RISKS))
    parser.add_argument("--action", choices=sorted(plan.ACTIONS))
    parser.add_argument("--scope", nargs=3, metavar=("REPO", "PLATFORM", "ACTION"), help="Independent preflight scope")
    parser.add_argument("--preflight-stdin", action="store_true", help="Read the original preflight request")
    parser.add_argument("--demo", action="store_true", help="Use a synthetic regression fixture")
    parser.add_argument("--strict", action="store_true", help="Exit 1 for open checks, dirty trees or review")
    parser.add_argument("--html", type=Path, help="Create a new, offline summary without task names")
    parser.add_argument("--lang", choices=("zh", "en", "ja", "ru"))
    args = parser.parse_args(argv)
    if args.scope and not args.preflight_stdin:
        parser.error("--scope requires --preflight-stdin")
    if args.lang and not args.html:
        parser.error("--lang requires --html")
    try:
        if args.demo:
            if args.target or args.task or args.route or args.preflight_stdin or args.action or args.risk:
                raise ValueError
            report = example()
        else:
            if not args.route or not args.task:
                parser.error("Supply --task and --route independently")
            conditions = None
            if args.preflight_stdin:
                raw = sys.stdin.buffer.read(preflight.MAX_BYTES + 1)
                if len(raw) > preflight.MAX_BYTES:
                    raise ValueError
                conditions = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=preflight.unique_keys)
                if not isinstance(conditions, dict):
                    raise ValueError
            report = review(args.target or Path("."), args.task, args.route, risks=args.risk,
                            action=args.action or "change", conditions=conditions, expected_scope=args.scope)
        if args.html:
            if args.html.suffix.lower() != ".html":
                parser.error("Expected an unused .html path")
            if __package__:
                from .feedback_report import render
            else:
                from feedback_report import render
            root = None if args.demo else args.target or Path(".")
            content = render(report, report_language(root, args.lang))
            with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
    except (OSError, TypeError, KeyError, ValueError, RuntimeError):
        parser.error("Check the local project, routes, conditions, journal and unused HTML destination")
    print(json.dumps(report, indent=2))
    return int(args.strict and report["status"] != "verified")


if __name__ == "__main__":
    raise SystemExit(main())
