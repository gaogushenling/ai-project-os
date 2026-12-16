"""Integration tests using independent temporary Git repositories only."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import workspace
from init_project_os import initialize


@unittest.skipUnless(shutil.which("git"), "Git required")
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        self.project = self.root / "docs/ai/project.json"
        initialize(self.root, date="2026-09-08")
        self.parent_head = self.repository(".")

    def git(self, folder, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            ["git", "-c", "core.hooksPath=disabled-hooks", "-c", "user.name=Tester",
             "-c", "user.email=test@example.org", "-c", "commit.gpgSign=false", *args],
            cwd=folder, check=True, capture_output=True, env=env,
        ).stdout.strip().decode()

    def repository(self, name, *, commit=True):
        directory = self.root / name
        directory.mkdir(exist_ok=True, parents=True)
        self.git(directory, "init", "-q")
        if commit:
            self.git(directory, "commit", "-qm", f"init {name}", "--allow-empty")
            return self.git(directory, "rev-parse", "HEAD")

    def declare(self, *paths):
        project = json.loads(self.project.read_bytes())
        project["repositories"] = [{"path": p, "role": "sample"} for p in paths]
        self.project.write_text(json.dumps(project), encoding="utf-8")

    def cli(self, *args, blocked=False):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "aios.py"), "workspace", "--target", str(self.root), *args],
            capture_output=True, encoding="utf-8",
            env={**os.environ, "GIT_DIR": str(self.root / "bogus"), "GIT_WORK_TREE": str(self.root / "bogus")},
        )
        self.assertEqual(1 if blocked else 0, result.returncode, result.stderr + result.stdout)
        self.assertNotIn("private-marker", result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertNotIn(str(self.root), str(report))
        self.assertEqual("blocked" if blocked else "ok", report["status"])
        return report

    def test_deepest_owner_raw_bytes_and_route_union_without_git_writes(self):
        api = self.repository("api")
        child = self.repository("api/inner")
        self.declare(".", "api", "api/inner")
        raw = b"private-marker\r\n"
        (self.root / "api/inner/source.py").write_bytes(raw)
        (self.root / "api/readme.md").write_bytes(b"title")
        routes = self.root / "docs/ai/routes.json"
        data = json.loads(routes.read_bytes())
        data["routes"]["verify"]["read"].append("api/inner/source.py")
        routes.write_text(json.dumps(data), encoding="utf-8")

        def snapshot():
            return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}

        before = snapshot()
        report = self.cli("--file", "api/readme.md", "--file", "api/inner/source.py",
                          "--route", "verify", "--route", "understand")
        self.assertEqual(before, snapshot())
        self.assertEqual(3, len(report["repositories"]))
        files = {entry["path"]: entry for entry in report["files"]}
        self.assertEqual(len(files), len(report["files"]))
        self.assertEqual(self.parent_head, files["AGENTS.md"]["head"])
        self.assertEqual(api, files["api/readme.md"]["head"])
        self.assertEqual({
            "path": "api/inner/source.py", "repository": "api/inner", "head": child,
            "declared": True, "sha256": hashlib.sha256(raw).hexdigest(),
        }, files["api/inner/source.py"])

    def test_selected_probes_follow_only_ancestors_and_deduplicate_shared_directories(self):
        self.repository("service")
        inner = self.repository("service/child")
        self.repository("service-other")
        self.declare(".", "service", "service/child", "service-other", *(f"absent{i}" for i in range(12)))
        files = ["service/child/one.md", "service/child/two.md"]
        for name in files:
            (self.root / name).write_bytes(b"item")
        with patch.object(workspace, "git", wraps=workspace.git) as run:
            report = workspace.inspect_workspace(self.root, files=files, selected_only=True)
        self.assertEqual("ok", report["status"])
        self.assertEqual([".", "service", "service/child"], [r["path"] for r in report["repositories"]])
        self.assertEqual([inner, inner], [f["head"] for f in report["files"]])
        self.assertEqual(10, run.call_count)  # three probes per root, one directory ownership check
        self.assertFalse(any("service-other" in call.args[0].parts for call in run.call_args_list))
        with patch.object(workspace, "git", wraps=workspace.git) as run:
            report = workspace.inspect_workspace(self.root, files=["AGENTS.md"], selected_only=True)
        self.assertEqual(4, run.call_count)
        self.assertEqual(self.parent_head, report["files"][0]["head"])
        full = workspace.inspect_workspace(self.root)
        self.assertEqual("blocked", full["status"])
        self.assertEqual(16, len(full["repositories"]))

    def test_selected_unregistered_parent_is_blocked_even_with_declared_grandchild(self):
        self.repository("outer")
        self.repository("outer/inner")
        self.declare(".", "outer/inner", "unrelated")
        (self.root / "outer/inner/data.md").write_bytes(b"item")
        report = workspace.inspect_workspace(self.root, files=["outer/inner/data.md"], selected_only=True)
        self.assertEqual("blocked", report["status"])
        self.assertEqual([{"code": "undeclared-repository", "path": "outer"}], report["issues"])

    def test_selected_rejects_bare_missing_and_malformed_owners(self):
        self.declare(".", "missing", "bad", "ordinary", "unused")
        self.git(self.root, "init", "-q", "--bare", "bare")
        for name in ("bare", "bad", "ordinary"):
            (self.root / name).mkdir(exist_ok=True)
            (self.root / name / "data.txt").write_bytes(b"private-marker")
        (self.root / "bad/.git").write_text("invalid", encoding="utf8")
        requested = [f"{name}/data.txt" for name in ("missing", "bare", "bad", "ordinary")]
        report = workspace.inspect_workspace(self.root, files=requested, selected_only=True)
        self.assertEqual("blocked", report["status"])
        issues = {i["path"]: i["code"] for i in report["issues"]}
        self.assertEqual("missing-repository", issues["missing"])
        self.assertEqual("missing-repository", issues["ordinary"])
        self.assertEqual("invalid-repository", issues["bad"])
        self.assertEqual("unconfirmed-owner", issues["bare/data.txt"])
        self.assertNotIn("unused", issues)
        self.assertTrue(all(f["head"] is None and f["repository"] is None for f in report["files"]))

    def test_undeclared_nested_repository_never_inherits_parent_head(self):
        nested = self.repository("nested")
        (self.root / "nested/item.md").write_bytes(b"private-marker")
        self.assertEqual(1, len(self.cli()["repositories"]))  # unrelated directories not scanned
        report = self.cli("--file", "nested/item.md", blocked=True)
        self.assertEqual([{"code": "undeclared-repository", "path": "nested"}], report["issues"])
        self.assertEqual(nested, report["files"][0]["head"])
        self.assertFalse(report["files"][0]["declared"])

    def test_gitfile_reusing_parent_database_is_not_a_child_repository(self):
        self.declare(".", "web")
        web = self.root / "web"
        web.mkdir()
        (web / ".git").write_bytes(b"gitdir: ../.git\n")
        (web / "a.md").write_bytes(b"private-marker")
        report = self.cli("--file", "web/a.md", blocked=True)
        self.assertIn({"path": "web", "code": "duplicate-git-dir"}, report["issues"])
        self.assertEqual(self.parent_head, report["repositories"][0]["head"])
        self.assertIsNone(report["files"][0]["head"])
        self.assertIsNone(report["files"][0]["repository"])

    def test_gitfile_with_distinct_git_directory_is_accepted(self):
        self.declare(".", "web")
        web = self.root / "web"
        web.mkdir()
        private = self.root.parent / "private-marker"
        self.git(web, "init", "-q", "--separate-git-dir", str(private))
        self.git(web, "commit", "-qm", "independent", "--allow-empty")
        (web / "a.md").write_bytes(b"private-marker")
        report = self.cli("--file", "web/a.md")
        self.assertEqual(self.git(web, "rev-parse", "HEAD"), report["files"][0]["head"])
        self.assertEqual("web", report["files"][0]["repository"])

    def test_missing_declaration_root_or_head_and_malformed_git_boundary(self):
        self.declare(".", "absent", "ordinary", "empty")
        self.repository("empty", commit=False)
        for path in ("ordinary", "broken"):
            (self.root / path).mkdir()
            (self.root / path / "data.txt").write_bytes(b"private-marker")
        (self.root / "broken/.git").write_bytes(b"invalid\n")
        report = self.cli("--file", "ordinary/data.txt", "--file", "broken/data.txt", blocked=True)
        issues = {entry["path"]: entry["code"] for entry in report["issues"]}
        self.assertEqual("missing-repository", issues["ordinary"])
        self.assertEqual("missing-repository", issues["absent"])
        self.assertEqual("missing-head", issues["empty"])
        self.assertEqual("invalid-repository", issues["broken"])
        for item in report["files"]:
            self.assertIsNone(item["head"])
            self.assertIsNone(item["repository"])

    def test_invalid_routes_private_paths_and_duplicate_roots(self):
        report = self.cli("--file", ".env", "--file", "../private-marker",
                          "--route", "unknown", "--file", ".git/config", blocked=True)
        self.assertEqual({"invalid-route", "invalid-file"}, {item["code"] for item in report["issues"]})
        self.assertFalse(report["files"])
        for paths in ((".", "."), ("../outside",), ("C:/external",), ("",)):
            self.declare(*paths)
            with patch.object(workspace, "git", side_effect=AssertionError("Untrusted Git command")):
                self.assertEqual("blocked", workspace.inspect_workspace(self.root)["status"])
                selected = workspace.inspect_workspace(self.root, files=["AGENTS.md"], selected_only=True)
                self.assertEqual("invalid-project", selected["issues"][0]["code"])

    def test_redirected_directory_cannot_supply_inputs_or_declared_roots(self):
        external = self.root.parent / "outside"
        external.mkdir()
        (external / "data.md").write_bytes(b"private-marker")
        folder = self.root / "alias"
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(external), str(folder))
        else:
            folder.symlink_to(external, target_is_directory=True)
        self.declare(".", "alias")
        report = self.cli("--file", "alias/data.md", blocked=True)
        selected = workspace.inspect_workspace(self.root, files=["alias/data.md"], selected_only=True)
        self.assertEqual(report, selected)
        self.assertFalse(report["files"])
        self.assertEqual({"missing-repository", "invalid-file"}, {item["code"] for item in report["issues"]})


if __name__ == "__main__":
    unittest.main()
