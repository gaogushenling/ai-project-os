"""End-to-end and boundary checks for the offline profile."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import project_profile
import recommend
from _common import portable_tree_hash, tree_hash
from install_project_integration import combined_skill_hash, mcp_block


class ProjectProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        text = data if isinstance(data, str) else json.dumps(data)
        path.write_bytes(text.encode())
        return path

    def inventory(self, declared, locked):
        self.write("docs/ai/capabilities.json", {"schema_version": 1, "capabilities": declared})
        self.write("docs/ai/capabilities.lock.json", {"schema_version": 1, "capabilities": locked})

    def report(self, task=""):
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        with patch("subprocess.Popen", side_effect=AssertionError("project command")), \
                patch("socket.socket", side_effect=AssertionError("network")):
            result = project_profile.profile(self.root, task)
        self.assertEqual(before, snapshot())
        self.assertNotIn("private-material", json.dumps(result))
        self.assertTrue(result["offline"])
        self.assertEqual(result["health"]["upstream"], "unchecked")
        self.assertEqual(result["health"]["runtime"], "unchecked")
        return result

    @staticmethod
    def codes(report):
        return {i["code"] for i in report["issues"]}

    def test_cli_limits_paths_to_explicit_requests(self):
        self.write("private-material/package.json", {"name": "never-share", "dependencies": {"vue": "3"}})
        cmd = [sys.executable, "-B", str(SCRIPTS / "aios.py"), "profile", "--target", str(self.root)]
        output = subprocess.run(cmd, capture_output=True, check=True).stdout.decode()
        self.assertIn("M1 package.json", output)
        self.assertNotIn("private-material", output)
        raw = subprocess.run(cmd + ["--show-paths", "--format", "json"], capture_output=True, check=True).stdout
        self.assertNotIn(b"never-share", raw)
        self.assertEqual(json.loads(raw)["components"][0]["source"], "private-material/package.json")
        self.assertNotEqual(0, subprocess.run(cmd + ["--apply"], capture_output=True).returncode)

    def test_workspace_and_explicit_file_dependencies_are_distinct(self):
        self.write("apps/web/package.json", {
            "dependencies": {"@private-material/ui": "workspace:^", "alias": "file:../../lib",
                             "vue": "3", "pg": "8", "other": "https://private-material.invalid/token"},
            "scripts": {"test": "echo private-material"}})
        self.write("packages/ui/package.json", {"name": "@private-material/ui"})
        self.write("lib/package.json", {"name": "private-material"})
        result = self.report("browser test private-material")
        self.assertEqual(result["links"], [
            {"from": "M1", "to": "M2", "basis": "relative-path"},
            {"from": "M1", "to": "M3", "basis": "workspace"}])
        self.assertEqual(result["components"][0]["dependency_count"], 5)
        self.assertEqual(result["profile"]["stack"], ["node", "postgresql", "vue"])
        self.assertEqual(result["recommendations"][0]["id"], "playwright-cli")
        self.assertTrue(all(s["alternatives"] for s in result["recommendations"]))

    def test_no_guess_for_ambiguous_remote_or_outside_projects(self):
        self.write("package.json", {"dependencies": {"a": "workspace:*", "b": "file:../outside",
                    "c": "https://private-material.invalid", "d": "workspace:*", "e": "file:/outside"}})
        for directory, name in (("one", "a"), ("two", "a"), ("three", "c"), ("examples", "d"),
                                ("node_modules/d", "d"), ("apps/web/sub", "d")):
            self.write(directory + "/package.json", {"name": name})
        result = self.report()
        self.assertEqual(len(result["components"]), 4)
        self.assertEqual(result["links"], [])
        self.assertEqual(self.codes(result), {"ambiguous-reference", "unresolved-reference"})

    def test_python_and_maven_link_candidates_are_not_resolved_installations(self):
        self.write("api/requirements.txt", "my_package>=1.2\npsycopg2-binary==1\n# pytest\n")
        self.write("lib/pyproject.toml", "[project]\nname='My-Package'\ndependencies=['pytest']\n")
        self.write("orders/pom.xml", """<project xmlns="http://maven.apache.org/POM/4.0.0"><dependencies>
            <dependency><groupId>private-material</groupId><artifactId>model</artifactId></dependency>
            <dependency><groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId></dependency></dependencies></project>""")
        self.write("model/pom.xml", "<project><parent><groupId>private-material</groupId></parent>"
                   "<artifactId>model</artifactId></project>")
        result = self.report()
        self.assertEqual(result["links"], [
            {"from": "M1", "to": "M2", "basis": "name-candidate"},
            {"from": "M4", "to": "M3", "basis": "name-candidate"}])
        self.assertTrue({"pytest", "postgresql", "spring-boot", "java", "python"} <= set(result["profile"]["stack"]))

    def test_lock_checks_are_local_and_compare_only_declared_root_packages(self):
        deps = {"dependencies": {"react": "^19"}}
        self.write("package.json", deps)
        lock = {"lockfileVersion": 3, "packages": {"": deps, "node_modules/react": {"version": "19.0.1"}}}
        self.write("package-lock.json", lock)
        self.assertEqual(self.report()["components"][0]["npm_lock"], "match")
        self.write("package.json", {"dependencies": {"react": "^18"}})
        self.assertIn("npm-lock-drift", self.codes(self.report()))
        self.write("package-lock.json", {"lockfileVersion": 1})
        self.assertEqual(self.codes(self.report()), {"npm-lock-unchecked"})

    def test_invalid_marker_or_unsafe_xml_does_not_populate_dependency_evidence(self):
        self.write("package.json", '{"dependencies":{"vue":"3"},"dependencies":{"react":"18"}}')
        self.write("pom.xml", '<!DOCTYPE project [<!ENTITY key "private-material">]><project/>')
        self.write("pyproject.toml", "[project]\ndependencies = 'pytest'")
        self.write("requirements.txt", "pytest" + (" " * recommend.detect.MAX_BYTES))
        report = self.report()
        self.assertEqual(self.codes(report), {"unreadable-manifest"})
        self.assertEqual(report["profile"]["stack"], ["java", "node", "python"])
        self.assertEqual(len(report["issues"]), 4)

    def test_linked_lock_is_not_opened_or_interpreted(self):
        self.write("package.json", {})
        external = self.root.parent / "private-material"
        external.write_text('{"lockfileVersion":3,"packages":{"":{}}}', encoding="utf-8")
        (self.root / "package-lock.json").hardlink_to(external)
        original = recommend.detect.read_small

        def check(path):
            self.assertNotEqual(path.name, "package-lock.json")
            return original(path)
        with patch.object(recommend.detect, "read_small", side_effect=check):
            result = project_profile.profile(self.root)
        self.assertEqual(self.codes(result), {"npm-lock-unchecked"})

    def test_real_skill_and_mcp_hashes_with_version_and_enablement_drift(self):
        location = ".agents/skills/systematic-debugging"
        skill = self.write(location + "/SKILL.md", "private-material")
        item = {"id": "systematic-debugging", "installed_path": location}
        entry = {"id": "superpowers", "type": "skill-project", "selected_skills": [item]}
        selected = [{**item, "revision": "local", "content_sha256": tree_hash(skill.parent)}]
        lock = {**entry, "revision": "local", "selected_skills": selected,
                "content_sha256": combined_skill_hash(selected)}
        block = mcp_block("context7", command="private-material", args=[], env_vars=[], url=None,
                          bearer_token_env_var=None, enabled=False)
        self.write(".codex/config.toml", block)
        mcp = {"id": "context7", "type": "mcp-server", "state": {"enabled": False}}
        mcp_lock = {**mcp, "config_sha256": hashlib.sha256(block.encode()).hexdigest()}
        self.inventory([entry, mcp], [lock, mcp_lock])
        result = self.report()
        self.assertEqual(self.codes(result), {"disabled"})
        self.assertEqual(result["health"]["skill_hashes_matched"], 1)
        self.assertEqual(result["health"]["mcp_hashes_matched"], 1)
        self.write(".codex/config.toml", block.replace("false", "true"))
        self.inventory([entry, mcp], [{**lock, "revision": "private-material"}, mcp_lock])
        self.assertEqual(self.codes(self.report()), {"state-drift", "hash-drift", "version-drift", "disabled"})

    def test_portable_hash_only_accepts_line_ending_drift_after_explicit_migration(self):
        location = ".agents/skills/systematic-debugging"
        skill = self.write(location + "/SKILL.md", "first\nsecond\n")
        raw = tree_hash(skill.parent)
        item = {"id": "systematic-debugging", "installed_path": location, "content_sha256": raw}
        entry = {"id": "superpowers", "type": "skill-project", "selected_skills": [item]}
        portable = portable_tree_hash(skill.parent, raw)
        self.inventory([entry], [entry])
        self.write(location + "/SKILL.md", "first\r\nsecond\r\n")
        self.assertIn("hash-drift", self.codes(self.report()))
        pinned = [{**item, "portable_sha256": portable}]
        self.inventory([entry], [{**entry, "selected_skills": pinned}])
        self.assertIn("hash-drift", self.codes(self.report()))
        self.inventory([entry], [{**entry, "selected_skills": pinned, "content_sha256": combined_skill_hash(pinned)}])
        self.assertEqual(self.report()["health"]["skill_hashes_matched"], 1)
        self.write(location + "/SKILL.md", "first\r\nthird\r\n")
        self.assertIn("hash-drift", self.codes(self.report()))

    def test_mcp_local_artifact_is_metadata_not_a_managed_config_block(self):
        entry = {"id": "codegraph", "type": "mcp-local", "scope": "project"}
        lock = {**entry, "artifact": "private-material.zip", "artifact_sha256": "a" * 64}
        self.inventory([entry], [lock])
        result = self.report("codegraph")
        self.assertEqual(result["issues"], [])
        self.assertIn("codegraph", result["profile"]["existing"])
        self.assertNotIn("codegraph", {row["id"] for row in result["recommendations"]})
        self.assertEqual(result["health"]["mcp_local_artifact_locks"], 1)
        self.assertEqual(result["health"]["mcp_hashes_matched"], 0)
        self.write(".codex/config.toml", '[mcp_servers.codegraph]\ncommand="private-material"')
        self.assertEqual(self.report()["issues"], [])

        for bad, code in (({"artifact_sha256": "invalid"}, "hash-drift"),
                          ({"artifact": ""}, "invalid-data"),
                          ({"type": "mcp-server"}, "lock-drift"),
                          ({"source_url": "private-material"}, "source-migration")):
            with self.subTest(code=code):
                self.inventory([entry], [{**lock, **bad}])
                result = self.report()
                self.assertIn(code, self.codes(result))
                self.assertEqual(result["health"]["mcp_local_artifact_locks"], 0)
        managed = {**entry, "type": "mcp-server"}
        self.inventory([managed], [{**lock, "type": "mcp-server"}])
        self.assertIn("hash-drift", self.codes(self.report()))

    def test_unlisted_selected_skill_does_not_imply_an_upstream_migration(self):
        folder = ".agents/skills/private-material"
        marker = self.write(folder + "/SKILL.md", "example")
        item = {"id": "private-material", "installed_path": folder, "content_sha256": tree_hash(marker.parent)}
        entry = {"id": "superpowers", "type": "skill-project", "selected_skills": [item]}
        self.inventory([entry], [entry])
        result = self.report()
        self.assertEqual(self.codes(result), {"catalog-unlisted"})
        self.assertEqual(result["health"]["skill_hashes_matched"], 1)
        self.write(folder + "/SKILL.md", "changed")
        self.assertIn("hash-drift", self.codes(self.report()))
        self.inventory([{**entry, "selected_skills": [{**item, "source_url": "private-material"}]}],
                       [{**entry, "selected_skills": [{**item, "source_url": "other"}]}])
        self.assertEqual(self.codes(self.report()), {"hash-drift", "catalog-unlisted", "lock-drift"})

    def test_overlap_and_floating_selector_do_not_leak_configuration(self):
        self.write(".codex/config.toml", '[mcp_servers.playwright]\nargs=["private-material@latest"]\n'
                   '[mcp_servers.chrome-devtools]\ncommand="private-material"')
        result = self.report("browser")
        self.assertEqual(self.codes(result), {"overlap", "floating-version"})
        self.assertFalse(any(r["id"] in recommend.GROUPS["browser"] for r in result["recommendations"]))

    def test_malformed_capability_inputs_remain_diagnostic(self):
        self.inventory([{"id": "private-material", "version": "private-material"}], [])
        self.write(".codex/config.toml", "mcp_servers = ['private-material']")
        self.assertTrue({"catalog-unlisted", "lock-drift", "invalid-config"} <= self.codes(self.report()))
        self.write("docs/ai/capabilities.json", {"schema_version": 2, "capabilities": []})
        self.assertIn("invalid-data", self.codes(self.report()))

    def test_large_graph_does_not_claim_complete_dependency_links(self):
        self.write("package.json", {"dependencies": {f"item{i}": "*" for i in range(4097)}})
        report = self.report()
        self.assertEqual(self.codes(report), {"graph-limit"})
        self.assertIsNone(report["components"][0]["dependency_count"])
        self.assertEqual(report["components"][0]["status"], "limited")

    def test_explicit_skill_revision_and_mixed_sources_are_not_silently_accepted(self):
        items = [{"id": name, "installed_path": ".agents/skills/" + name}
                 for name in ("systematic-debugging", "verification-before-completion")]
        locked = []
        for i, item in enumerate(items):
            path = self.write(item["installed_path"] + "/SKILL.md", "local")
            locked.append({**item, "revision": str(i), "content_sha256": tree_hash(path.parent)})
        items[0]["revision"] = "private-material"
        entry = {"id": "superpowers", "type": "skill-project", "selected_skills": items}
        self.inventory([entry], [{**entry, "revision": "mixed", "selected_skills": locked}])
        result = self.report()
        self.assertEqual(self.codes(result), {"mixed-revisions", "version-drift"})
        self.assertEqual(result["health"]["skill_hashes_matched"], 2)

    def test_optional_dependency_overrides_local_reference(self):
        self.write("lib/package.json", {"name": "lib"})
        self.write("app/package.json", {"dependencies": {"lib": "file:../lib"},
                                       "optionalDependencies": {"lib": "https://example.invalid/lib.tgz"}})
        self.assertEqual(self.report()["links"], [])
        self.write("app/package.json", {"dependencies": {"lib": "https://example.invalid/lib.tgz"},
                                       "optionalDependencies": {"lib": "file:../lib"}})
        self.assertEqual(self.report()["links"], [{"from": "M1", "to": "M2", "basis": "relative-path"}])

    def test_unsafe_or_unmatched_lock_never_walks_the_project_or_skill_tree(self):
        name = "systematic-debugging"
        folder = ".agents/skills"
        location = folder + "/" + name
        self.write("SKILL.md", "project")
        self.write(location + "/SKILL.md", "local")
        self.write("other/" + name + "/SKILL.md", "other")
        self.write(folder + "/SKILL.md", "collection")

        def entry(path, digest):
            return {"id": "superpowers", "type": "skill-project", "selected_skills": [
                {"id": name, "installed_path": path, "content_sha256": digest}
            ]}

        good = "0" * 64
        for declared, locked, digest in (
                (".", ".", None), (".", ".", good), (folder, folder, good),
                (location, location, None), (location, location, "x" * 64),
                ("other/" + name, "other/" + name, good),
                ("mismatch", location, good), (None, location, good)):
            with self.subTest(declared=declared, locked=locked, digest=digest):
                self.inventory([entry(declared, digest)] if declared else [], [entry(locked, digest)])
                with patch.object(recommend, "matches_tree_hash", side_effect=AssertionError("unsafe hash")):
                    result = self.report()
                self.assertTrue(self.codes(result) & {"hash-drift", "unsafe-path", "lock-drift"})
                self.assertEqual(0, result["health"]["skill_hashes_matched"])

    def test_custom_skill_directory_accepts_only_direct_named_installations(self):
        path = ".claude/skills/systematic-debugging"
        skill = self.write(path + "/SKILL.md", "custom")
        entry = {"id": "superpowers", "type": "skill-project", "selected_skills": [
            {"id": "systematic-debugging", "installed_path": path, "content_sha256": tree_hash(skill.parent)}
        ]}
        self.inventory([entry], [entry])
        self.assertIn("unsafe-path", self.codes(self.report()))
        self.write("docs/ai/capabilities.json", {"schema_version": 1, "skill_directory": ".claude/skills",
                                                "capabilities": [entry]})
        self.assertEqual(1, self.report()["health"]["skill_hashes_matched"])

    def test_mcp_config_with_conflicting_paths_or_missing_digest_is_not_read(self):
        path = ".codex/config.toml"
        config = self.write(path, "[mcp_servers.context7]\ncommand = 'private-material'")
        entry = {"id": "context7", "type": "mcp-server", "config_path": path}
        original = recommend.detect.read_small

        def check(file):
            self.assertNotEqual(file, config)
            return original(file)

        for saved in (entry, {**entry, "config_sha256": "0" * 64, "config_path": "other.toml"}):
            self.inventory([entry], [saved])
            with patch.object(recommend.detect, "read_small", side_effect=check):
                report = self.report()
            self.assertTrue(self.codes(report) & {"hash-drift", "lock-drift"})
            self.assertEqual(report["health"]["mcp_hashes_matched"], 0)
