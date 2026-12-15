#!/usr/bin/env python3
"""Optional online check of catalog paths on GitHub, without installing or executing upstream code."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

CATALOG = Path(__file__).resolve().parents[1] / "references/recommended-integrations.json"
REPOSITORY = re.compile(r"https://github\.com/[A-Za-z0-9][A-Za-z0-9-]*/(?!\.{1,2}$)[A-Za-z0-9_.-]+")


def license_heading(text):
    fence = ""
    for line in text.splitlines():
        if fence:
            if re.fullmatch(r" {0,3}" + fence + r"\s*", line):
                fence = ""
        elif match := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
            fence = match[1] + "+"
        elif re.fullmatch(r" {0,3}#{1,6}\s+license\s*#*\s*", line, re.I):
            return True
    return False


def problems(item, branch, files, readme=""):
    repo = item["repository_url"]
    blob, tree = (f"{repo}/{kind}/{branch}/" for kind in ("blob", "tree"))
    errors = []
    license_url = item["license_url"]
    if license_url in (repo + "#license", blob + "README.md#license"):
        if "README.md" not in files or not license_heading(readme):
            errors.append("missing README.md#license")
    elif not license_url.startswith(blob) or license_url[len(blob):] not in files:
        errors.append("invalid license path " + license_url)

    source = item["source_url"]
    if source != repo:
        directory = source.removeprefix(tree) + "/"
        valid = (source.startswith(blob) and source[len(blob):] in files) or (
            source.startswith(tree) and any(path.startswith(directory) for path in files))
        if not valid:
            errors.append("invalid source path " + source)

    for skill in item.get("recommended_skills", []):
        license_url = skill.get("license_url")
        if license_url and (not license_url.startswith(blob) or license_url[len(blob):] not in files):
            errors.append(f"{skill['id']} invalid license path {license_url}")
        url = skill["source_url"]
        if url.startswith(tree):
            url = blob + url[len(tree):] + "/SKILL.md"
        if not url.startswith(blob) or not url.endswith("/SKILL.md") or url[len(blob):] not in files:
            errors.append(f"{skill['id']} invalid SKILL.md path {url}")
    return errors


def check(item, timeout):
    repo = item["repository_url"]
    if not REPOSITORY.fullmatch(repo):
        raise ValueError("Only https://github.com/owner/repository is supported")
    # Ignore inherited Git directories, URL rewrites, credentials and hooks.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="https", GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    with tempfile.TemporaryDirectory() as work:
        def git(*args):
            return subprocess.run(
                ["git", "-c", "http.followRedirects=false", *args], cwd=work, env=env,
                stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=timeout,
                encoding="utf-8", errors="replace",
            ).stdout

        git("clone", "--filter=blob:none", "--no-tags", "--depth=1", "--no-checkout",
            "--template=", "--", repo, ".")
        sha = git("rev-parse", "HEAD").strip()
        branch = git("symbolic-ref", "--short", "HEAD").strip()
        entries = git("ls-tree", "-r", "-z", "HEAD").split("\0")
        files = {line.partition("\t")[2] for line in entries if line.startswith("100")}
        readme = ""
        if item["license_url"].endswith("#license") and "README.md" in files:
            readme = git("cat-file", "blob", "HEAD:README.md")
        return sha, branch, problems(item, branch, files, readme)


def audit(items, timeout):
    failed = 0
    print("Paths and README license headings only. License terms, safety and functionality are unverified.")
    for item in items:
        name = item["id"]
        try:
            sha, branch, errors = check(item, timeout)
            print(f"{name} {branch} {sha}", "FAIL" if errors else "OK", flush=True)
            for message in errors:
                print("  " + message)
            failed += bool(errors)
        except subprocess.TimeoutExpired:
            print(f"{name} FAIL Git timeout ({timeout}s)")
            failed += 1
        except (subprocess.CalledProcessError, OSError) as error:
            print(f"{name} FAIL Git/network or local I/O error ({type(error).__name__})")
            failed += 1
        except ValueError as error:
            print(f"{name} FAIL {error}")
            failed += 1
    print(f"Checked {len(items)} repositories, {failed} failed.")
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=60, help="Seconds per Git command (default 60)")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("timeout must be positive")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    return audit(catalog["skill_projects"] + catalog["mcp_servers"], args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
