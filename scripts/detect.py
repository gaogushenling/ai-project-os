#!/usr/bin/env python3
"""Suggest local project facts from bounded marker checks. Never run project commands."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import tempfile
import tomllib
from collections import Counter
from pathlib import Path

if __package__:
    from ._common import layer_hint
else:
    from _common import layer_hint


SKIP = {"node_modules", "vendor", "venv", "target", "build", "out", "dist", "__pycache__", "coverage"}
LOCKS = {"package-lock.json": "npm", "npm-shrinkwrap.json": "npm", "pnpm-lock.yaml": "pnpm",
         "yarn.lock": "yarn", "bun.lock": "bun", "bun.lockb": "bun"}
MAX_DIRS = 128
MAX_BYTES = 1024 * 1024


FRAMEWORKS = {
    "@angular/core", "@nestjs/core", "astro", "electron", "express", "fastify", "next",
    "nuxt", "react", "react-native", "solid-js", "svelte", "vite", "vue",
}
PYTHON_VERSION = r"(?:~=|[<>!]=?|===?)?\s*\d{1,3}(?:\.(?:\d{1,3}|\*)){0,3}"
CHECK_COMMAND = re.compile(
    r"(?:(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(test|lint|build|typecheck|check)"
    r"|(?:mvn|\./mvnw)\s+(test|verify|package)"
    r"|((?:python3?\s+-m\s+)?(?:pytest|unittest)))"
    r"(?=\s|$)"
)


def workflow_checks(text: str) -> list[str]:
    """Recognize literal run steps only. Never return shell text or its arguments."""
    checks = set()
    block = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if block is not None and indent > block:
            command = line.strip()
        else:
            block = None
            step = re.fullmatch(r"\s*(?:-\s+)?run:\s*(.*)", line)
            if not step:
                continue
            command = step[1].strip()
            if command in ("|", "|-"):
                block = indent
                continue
        match = CHECK_COMMAND.match(command)
        if match:
            checks.add(match[1] or match[2] or "test")
    return sorted(checks)


def service_count(text: str) -> int | None:
    """Count unique direct keys in a simple block-style services mapping."""
    active = False
    names = set()
    indent = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if "\t" in line or line.strip() in ("---", "..."):
            return None
        depth = len(line) - len(line.lstrip())
        if depth == 0:
            active = bool(re.fullmatch(r"services:\s*(?:#.*)?", line))
            if active and names:
                return None
            continue
        if not active:
            continue
        indent = indent or depth
        if depth > indent:
            continue
        service = re.fullmatch(r"([A-Za-z0-9_.-]+):\s*(?:#.*)?", line.strip())
        if depth != indent or not service or service[1] in names:
            return None
        names.add(service[1])
    return len(names) or None


def regular(path: Path, directory: bool = False) -> bool:
    """Exclude links and Windows reparse points, including intermediate directories."""
    try:
        info = path.lstat()
    except OSError:
        return False
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    return stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def exists(base: Path, name: str, directory: bool = False) -> bool:
    path = base / name
    return all(regular(parent, True) for parent in path.parents if parent.is_relative_to(base)) and regular(path, directory)


def read_small(path: Path) -> str:
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Manifest exceeds size limit")
    return data.decode("utf-8-sig")


def directories(root: Path, unknown: list[str]):
    pending = [(root, 0)]
    scanned = 0
    for base, depth in pending:
        yield base
        if depth == 2 or scanned > 4096 or len(pending) >= MAX_DIRS:
            continue
        try:
            for path in base.iterdir():
                scanned += 1
                if scanned > 4096 or len(pending) >= MAX_DIRS:
                    unknown.append("Directory scan limit reached. Inspect remaining repositories separately.")
                    break
                if not path.name.startswith(".") and path.name not in SKIP and regular(path, True):
                    pending.append((path, depth + 1))
        except OSError:
            unknown.append("A directory could not be inspected.")


def package_manager(base: Path, data: dict) -> str | None:
    candidates = {value for key, value in LOCKS.items() if exists(base, key)}
    if "packageManager" in data:
        match = re.fullmatch(r"(npm|pnpm|yarn|bun)(?:@[^\s]+)?", str(data["packageManager"]))
        if not match:
            return None
        candidates.add(match[1])
    return next(iter(candidates)) if len(candidates) == 1 else None


def detect(root: Path) -> dict:
    if not root.is_dir():
        raise ValueError("Expected a project directory")
    repositories, evidence, commands = [], [], []
    unknown = ["Confirm product scope, repository ownership, command results and delivery gates."]

    for base in sorted(directories(root, unknown)):
        cwd = base.relative_to(root).as_posix()

        def record(kind, name, **details):
            evidence.append({"kind": kind, "source": (base / name).relative_to(root).as_posix(), **details})
            return evidence[-1]

        def suggest(name, command, source, declared=False):
            commands.append({
                "name": name, "command": command, "cwd": cwd,
                "source": (base / source).relative_to(root).as_posix(),
                "basis": "declared" if declared else "inferred", "verified": False,
            })

        if exists(base, ".git", True) or exists(base, ".git"):
            repositories.append({"path": cwd, "source": (base / ".git").relative_to(root).as_posix()})
        for name in ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md"):
            if exists(base, name):
                record("instructions", name)
        for name in (".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml", ".circleci/config.yml"):
            if exists(base, name):
                record("ci", name)
        for name in (".github/workflows", ".gitea/workflows"):
            if exists(base, name, True):
                try:
                    for index, path in enumerate((base / name).iterdir()):
                        if index >= 64:
                            unknown.append(f"Workflow scan limit reached for {cwd}.")
                            break
                        if regular(path) and path.suffix in (".yml", ".yaml"):
                            record("ci", path.relative_to(base), checks=workflow_checks(read_small(path)))
                except (OSError, ValueError):
                    unknown.append(f"Review {cwd} workflows manually.")
        for name in ("compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"):
            if exists(base, name):
                fact = record("compose", name)
                try:
                    count = service_count(read_small(base / name))
                    if count is not None:
                        fact["service_count"] = count
                except (OSError, ValueError):
                    unknown.append(f"Review {cwd} {name} manually.")
                suggest("compose_check", f"docker compose -f {name} config --quiet", name)
        if exists(base, "pom.xml"):
            record("maven", "pom.xml")
            suggest("test", "mvn test", "pom.xml")
            suggest("build", "mvn package", "pom.xml")
        python_facts = {}
        for name in ("pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "pytest.ini"):
            if exists(base, name):
                python_facts[name] = record("python", name)
        pytest_source = "pytest.ini" if exists(base, "pytest.ini") else None
        if exists(base, "pyproject.toml"):
            try:
                metadata = tomllib.loads(read_small(base / "pyproject.toml"))
                project = metadata.get("project", {})
                version = project.get("requires-python") if isinstance(project, dict) else None
                if (isinstance(version, str) and len(version) <= 100 and version.isprintable()
                        and re.fullmatch(rf"{PYTHON_VERSION}(?:\s*,\s*{PYTHON_VERSION})*", version)):
                    python_facts["pyproject.toml"]["requires_python"] = version
                if isinstance(metadata.get("tool"), dict) and "pytest" in metadata["tool"]:
                    pytest_source = "pyproject.toml"
            except (OSError, ValueError, TypeError, RecursionError):
                unknown.append(f"Review {cwd} pyproject.toml manually.")
        if pytest_source:
            suggest("test", "python -m pytest", pytest_source)
        if not exists(base, "package.json"):
            continue
        node = record("node", "package.json")
        try:
            data = json.loads(read_small(base / "package.json"))
            if not isinstance(data, dict) or not isinstance(data.get("scripts", {}), dict):
                raise ValueError("Invalid package metadata")
        except (OSError, ValueError, RecursionError):
            unknown.append(f"Review {cwd} package.json manually.")
            continue
        node["frameworks"] = sorted({
            key for section in ("dependencies", "devDependencies")
            if isinstance(data.get(section), dict) for key in data[section] if key in FRAMEWORKS
        })
        manager = package_manager(base, data)
        if not manager:
            unknown.append(f"Confirm the package manager for {cwd}.")
        for name in ("dev", "test", "lint", "build", "start", "typecheck"):
            value = data.get("scripts", {}).get(name)
            if isinstance(value, str) and value.strip() and "no test specified" not in value.lower():
                suggest(name, f"{manager or 'npm'} run {name}", "package.json", bool(manager))

    evidence.sort(key=lambda item: item["source"])
    return {"repositories": repositories, "evidence": evidence, "commands": commands,
            "unknown": unknown, "applied": []}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate project key")
        result[key] = value
    return result


def apply(root: Path, report: dict) -> None:
    relative = "docs/ai/project.json"
    path = root / relative
    if not exists(root, relative):
        raise ValueError("Expected a local project.json")
    original = read_small(path)
    data = json.loads(original, object_pairs_hook=unique_keys)
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("project"), dict) or not isinstance(data.get("commands"), dict)):
        raise ValueError("Unexpected project schema")
    commands = data["commands"]
    candidates = [item for item in report["commands"] if item["cwd"] == "."]
    counts = Counter(item["name"] for item in candidates)
    updates = []
    for item in candidates:
        key = item["name"]
        if (item["basis"] == "declared" and counts[key] == 1 and key in commands
                and isinstance(commands[key], str) and commands[key].strip() in ("", "TODO")):
            commands[key] = {"command": item["command"], "cwd": "."}
            updates.append(f"commands.{key}")
    if not updates:
        return
    rendered = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
    try:
        tmp.write_bytes(rendered.encode("utf-8"))
        tmp.chmod(stat.S_IMODE(path.stat().st_mode))
        if not exists(root, relative) or read_small(path) != original:
            raise ValueError("Project data changed")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    report["applied"] = updates


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--check-parents", action="store_true",
                        help="Check parent directories for layer markers without opening their files")
    parser.add_argument("--apply", action="store_true", help="Fill empty root command placeholders only")
    args = parser.parse_args()
    try:
        root = args.target.resolve()
        report = detect(root)
        levels, hint = layer_hint(root, args.check_parents)
        if levels:
            report["ancestor_levels"] = levels
        if hint:
            report["unknown"].insert(0, hint)
        if args.apply:
            apply(root, report)
    except (OSError, ValueError, TypeError, RuntimeError):
        error = "Check the target directory and, for --apply, a local initialized project.json. No commands were run."
        print(json.dumps({"error": error, "applied": []}) if args.format == "json" else error)
        return 1
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print("Candidates only. No project commands were run.")
        for item in report["repositories"]:
            print(f"Git marker: {item['source']}")
        for item in report["evidence"]:
            details = {k: v for k, v in item.items() if k not in ("kind", "source")}
            suffix = f" {json.dumps(details)}" if details else ""
            print(f"{item['kind']}: {item['source']}{suffix}")
        for item in report["commands"]:
            print(f"{item['cwd']} [{item['source']}, {item['basis']}]: {item['command']}")
        for message in report["unknown"]:
            print(f"- {message}")
        for key in report["applied"]:
            print(f"Filled {key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
