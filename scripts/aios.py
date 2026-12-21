#!/usr/bin/env python3
"""Work with a project from a checkout of AI Project OS."""

import argparse
from pathlib import Path
import runpy
import sys

COMMANDS = {
    "events": ("events", "Poll task states via read-only JSON or JSON Lines"),
    "dashboard": ("dashboard", "Create a private offline workbench from project facts, tasks and decisions"),
    "trial": ("trial", "Compare proposed rules against replay, paired trials and rollout observations"),
    "flow": ("flow", "Plan reusable stages, review deliverables and resume affected tasks"),
    "worktrees": ("worktrees", "Find overlapping edits across local Git worktrees"),
    "plan": ("plan", "Select change-specific acceptance checks and review effort"),
    "feedback": ("feedback", "Reconcile a fresh handoff with actual checks and recommend the next action"),
    "preflight": ("preflight", "Check execution conditions and distinguish a retry from a regression"),
    "capture": ("capture", "Preview or run an explicit check and preserve its original outcome"),
    "snapshot": ("snapshot", "Compare selected files before setup without writing to the project"),
    "demo": ("demo", "Try three disposable Git projects"),
    "profile": ("project_profile", "Inspect local dependency links and Skill/MCP health offline"),
    "detect": ("detect", "Discover project facts and candidate commands"),
    "init": ("init_project_os", "Prepare a collaboration layer"),
    "bridge": ("bridge", "Preview a tool-specific instruction pointer"),
    "doctor": ("doctor", "Check setup, entry points and Git history"),
    "portable-locks": ("portable_locks", "Inspect or migrate verified Skill locks for LF/CRLF checkouts"),
    "focus": ("focus", "Find optional evidence ranges and measure the selected input"),
    "workspace": ("workspace", "Check repository ownership of routed inputs and files"),
    "context": ("context", "Inspect routes, gates and file sizes"),
    "handoff": ("handoff", "Record a reported check and fingerprints of its inputs"),
    "case-study": ("case_study", "Replay handoffs across pinned public Git revisions"),
    "observe": ("observations", "Preview or append one outcome to a local, ignored journal"),
    "first-attempts": ("first_attempts", "Reconcile multi-repository verdicts and restarted attempt numbers"),
    "recovery-check": ("recovery_check", "Compare a live handoff with an independent expected verdict"),
    "insights": ("insights", "Review outcome trends, evidence coverage and next checks"),
    "metrics": ("metrics", "Measure acceptance, recurrence, recovery and recorded usage"),
    "benchmark": ("benchmark", "Replay the cart regression or summarize paired measurements"),
    "recommend": ("recommend", "Match a task and local stack to a short list of tools"),
    "graph": ("graph", "Inspect cross-file links in an existing CodeGraph index"),
    "hook": ("hook", "Translate a client event into a local handoff reminder"),
    "knowledge": ("knowledge", "Check domain records, focus the reading list or render a project wiki"),
    "learn": ("learn", "Review recurring failures, retry limits and measured tool outcomes"),
    "board": ("board", "Review a set of handoffs, dependencies, write conflicts and recorded usage"),
    "relay": ("relay", "Read a versioned handoff with current routes, gates and evidence"),
    "resume": ("find_handoffs", "Find handoffs for an exact task ID"),
    "memory": ("memory", "Review, archive or restore memory"),
    "upgrade": ("upgrade", "Plan, apply or roll back a protocol update"),
    "validate": ("validate_project_os", "Check project files and installed capabilities"),
    "catalog": ("list_recommended_integrations", "List opt-in integrations"),
    "install": ("install_project_integration", "Install a selected integration"),
    "check": ("self_check", "Run the package self-check"),
}


def main():
    # The kit can live inside the target. Even the first import must leave it untouched.
    sys.dont_write_bytecode = True
    if __package__:
        from ._common import VERSION
    else:
        from _common import VERSION

    # Redirected Windows streams can inherit a legacy code page. Keep JSON and
    # paths round-trippable even when the terminal encoding cannot represent them.
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    help_text = "\n".join(f"  {name:10} {summary}" for name, (_, summary) in COMMANDS.items())
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=help_text + "\n\nRun aios.py COMMAND --help for options.",
    )
    parser.add_argument("--version", action="version", version=f"AI Project OS {VERSION}")
    parser.add_argument("command", choices=COMMANDS, metavar="COMMAND")
    if len(sys.argv) == 1:
        parser.print_help()
        return
    args = parser.parse_args(sys.argv[1:2])
    path = Path(__file__).with_name(COMMANDS[args.command][0] + ".py")
    sys.argv = [str(path), *sys.argv[2:]]
    runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    main()
