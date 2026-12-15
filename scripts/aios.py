#!/usr/bin/env python3
"""Work with a project from a checkout of AI Project OS."""

import argparse
from pathlib import Path
import runpy
import sys


COMMANDS = {
    "demo": ("demo", "Try three disposable Git projects"),
    "detect": ("detect", "Discover project facts and candidate commands"),
    "init": ("init_project_os", "Prepare a collaboration layer"),
    "bridge": ("bridge", "Preview a tool-specific instruction pointer"),
    "doctor": ("doctor", "Check setup, entry points and Git history"),
    "context": ("context", "Inspect routes, gates and file sizes"),
    "handoff": ("handoff", "Record a reported check and fingerprints of its inputs"),
    "benchmark": ("benchmark", "Replay the cart regression or summarize paired measurements"),
    "recommend": ("recommend", "Match a task and local stack to a short list of tools"),
    "resume": ("find_handoffs", "Find handoffs for an exact task ID"),
    "memory": ("memory", "Review, archive or restore memory"),
    "upgrade": ("upgrade", "Plan, apply or roll back a protocol update"),
    "validate": ("validate_project_os", "Check project files and installed capabilities"),
    "catalog": ("list_recommended_integrations", "List opt-in integrations"),
    "install": ("install_project_integration", "Install a selected integration"),
    "check": ("self_check", "Run the package self-check"),
}


def main():
    # Redirected Windows streams can inherit a legacy code page. Keep JSON and
    # paths round-trippable even when the terminal encoding cannot represent them.
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    help_text = "\n".join(f"  {name:10} {summary}" for name, (_, summary) in COMMANDS.items())
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=help_text + "\n\nRun aios.py COMMAND --help for options.",
    )
    parser.add_argument("--version", action="version", version="AI Project OS 0.3.0")
    parser.add_argument("command", choices=COMMANDS, metavar="COMMAND")
    if len(sys.argv) == 1:
        parser.print_help()
        return
    args = parser.parse_args(sys.argv[1:2])
    path = Path(__file__).with_name(COMMANDS[args.command][0] + ".py")
    sys.argv = [str(path), *sys.argv[2:]]
    sys.dont_write_bytecode = True
    runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    main()
