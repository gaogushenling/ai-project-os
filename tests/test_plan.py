"""Read-only planning over proposed and actual Git changes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import plan


DOCS = {"task": "private-7", "paths": ["docs/private-guide.md"]}


def reports(report):
    return [{"id": check["id"], "result": "passed", "plan_sha256": report["plan_sha256"],
             "sha256": plan.digest(check)} for check in report["checks"]]


class PlanTests(unittest.TestCase):
    def cli(self, *args, raw=b"", code=0, env=None):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/plan.py"), *args],
                           input=raw, capture_output=True, env=env)
        self.assertEqual(p.returncode, code, p.stderr)
        for text in (b"private-", b"Traceback"):
            self.assertNotIn(text, p.stderr + p.stdout)
        if code == 2:
            self.assertFalse(p.stdout)
            return
        return json.loads(p.stdout)

    def test_documentation_stays_light_without_removing_native_checks(self):
        result = self.cli("--stdin", raw=json.dumps(DOCS).encode(), code=0)
        self.assertEqual(result["level"], "simple")
        self.assertEqual(result["resources"]["mode"], "direct")
        self.assertTrue(result["advisory_only"] and result["preserve_native_gates"])
        self.assertEqual(result["missing"], ["docs", "native"])
        data = {**DOCS, "evidence": reports(result)}
        self.assertEqual("reported", self.cli("--stdin", "--require-evidence",
                                             raw=json.dumps(data).encode())["status"])
        self.assertEqual("unverified", self.cli("--stdin", "--require-evidence",
                                               raw=json.dumps(DOCS).encode(), code=1)["status"])

    def test_role_suggestions_do_not_change_evidence_or_authorize_parallel_work(self):
        simple = self.cli("--stdin", "--roles", raw=json.dumps(DOCS).encode())
        self.assertEqual(["implementation"], [item["role"] for item in simple["assignments"]])
        plain = self.cli("--demo")
        split = self.cli("--demo", "--roles")
        roles = split.pop("assignments")
        self.assertEqual(plain, split)
        self.assertEqual({"implementation", "visual_review", "integration_review", "independent_review"},
                         {item["role"] for item in roles})
        self.assertCountEqual([k for item in roles for k in item["checks"]],
                              [check["id"] for check in split["checks"]])
        self.assertTrue(all(item["read_only"] for item in roles if item["role"] != "implementation"))
        sensitive = self.cli("--stdin", "--roles", raw=json.dumps({**DOCS, "action": "deploy"}).encode())
        self.assertTrue(sensitive["requires_confirmation"])
        self.assertFalse(sensitive["resources"]["parallel"])

    def test_parallel_only_when_complex_and_independent(self):
        data = json.loads((ROOT / "examples/plan.json").read_bytes())
        result = self.cli("--demo")
        self.assertEqual(result["source"], "demo")
        self.assertTrue(result["resources"]["parallel"])
        self.assertEqual(result["level"], "complex")
        self.assertEqual([row["id"] for row in result["checks"]],
                         ["native", "focused", "regression", "boundary", "contract", "ui", "integration", "review"])
        self.assertNotEqual(result["plan_sha256"], plan.build(data)["plan_sha256"])
        dependent = plan.build({**data, "independent": False})
        self.assertFalse(dependent["resources"]["parallel"])
        standard = plan.build({**DOCS, "paths": ["scripts/run.ps1"], "independent": True})
        self.assertEqual(standard["level"], "standard")
        self.assertEqual(standard["missing"], ["focused", "native", "review"])
        self.assertFalse(standard["resources"]["parallel"])

    def test_sensitive_action_and_risk_are_independent_of_report_status(self):
        for action in ("publish", "delete", "deploy", "migrate"):
            with self.subTest(action=action):
                payload = {**DOCS, "action": action, "independent": True, "repositories": 2}
                result = plan.build(payload)
                self.assertEqual(result["level"], "sensitive")
                self.assertFalse(result["resources"]["parallel"])
                self.assertIn("rollback", result["missing"])
                result = plan.build({**payload, "evidence": reports(result)})
                self.assertEqual(result["status"], "reported")
                self.assertTrue(result["requires_confirmation"] and result["advisory_only"])
        paths = ["private-db/migrations/a.sql", "src/auth/parse.py", ".github/workflows/lint.yml",
                 "src/AmountValidator.java", "package-lock.json", "resume.py"]
        result = plan.build({**DOCS, "paths": paths})
        self.assertEqual(result["risks"], ["automation", "boundary", "data", "dependencies", "recovery", "security"])
        self.assertTrue(result["requires_confirmation"])
        self.assertNotIn("private-", json.dumps(result))

    def test_renaming_a_task_or_changing_inputs_invalidates_reports(self):
        payload = {**DOCS, "paths": ["a.md", "b.md"], "input_sha256": "a" * 64}
        initial = plan.build(payload)
        payload["evidence"] = reports(initial)
        payload["paths"].reverse()
        self.assertEqual(plan.build(payload)["plan_sha256"], initial["plan_sha256"])
        for change in ({"task": "private-8"}, {"input_sha256": "b" * 64}, {"paths": ["c.md"]},
                       {"action": "fix"}, {"risks": ["ui"]}, {"repositories": 2}):
            with self.subTest(change=change):
                result = plan.build({**payload, **change})
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(result["stale"], ["docs", "native"])

    def test_failed_reports_are_never_replaced_by_appending_a_pass(self):
        items = reports(plan.build(DOCS))
        items[0]["result"] = "failed"
        raw = json.dumps({**DOCS, "evidence": items}).encode()
        report = self.cli("--stdin", "--require-evidence", raw=raw, code=1)
        self.assertEqual(report["failed"], ["native"])
        self.assertEqual(report["status"], "blocked")
        for extra in ({"result": "passed"}, {"id": "unknown"}, {"sha256": "invalid"}, {"ok": True}):
            raw = json.dumps({**DOCS, "evidence": [*items, {**items[0], **extra}]}).encode()
            self.cli("--stdin", raw=raw, code=2)

    def test_reject_ambiguous_or_unsafe_declarations(self):
        for update in ({"paths": []}, {"paths": ["../private-a"]}, {"paths": ["D:/private-a.md"]},
                       {"paths": ["a", "a"]}, {"paths": ["a\nb"]}, {"paths": [".git/config"]},
                       {"risks": ["unknown"]}, {"repositories": True}, {"independent": 1}, {"unknown": "x"},
                       {"action": "publish-now"}, {"evidence": "ok"}, {"input_sha256": "a"}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                plan.build({**DOCS, **update})
        self.cli("--stdin", raw=b'{"paths":[],"paths":["x"],"task":"private-1"}', code=2)
        self.cli("--demo", "--action", "fix", code=2)
        self.cli("--staged", "--task", "private-8", code=2)

    def test_real_git_blobs_not_worktree_bytes_or_ambient_index_determine_the_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}

            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, "-c", "user.name=Test",
                                                "-c", "user.email=demo@example.org", "-c", "commit.gpgsign=false",
                                                *args], env=env, stderr=subprocess.PIPE).decode().strip()

            git("init", "-q")
            name = root / "private-validator.py"
            name.write_bytes(b"one\n")
            git("add", "--", name.name)
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            common = ("--target", tmp, "--task", "private-7")
            self.cli(*common, "--staged", code=2)
            self.cli(*common, "--base", base, code=2)
            self.cli(*common, "--base", base[:10], code=2)
            name.write_bytes(b"two\n")
            git("add", "--", name.name)
            first = self.cli(*common, "--staged", env={**env, "GIT_INDEX_FILE": str(root / "wrong")})
            self.assertIn("boundary", first["missing"])
            self.assertEqual(first["paths_count"], 1)
            name.write_bytes(b"three\n")
            self.assertEqual(first, self.cli(*common, "--staged"))
            evidence = json.dumps(reports(first)).encode()
            self.cli(*common, "--staged", "--evidence-stdin", "--require-evidence", raw=evidence)
            git("add", "--", name.name)
            changed = self.cli(*common, "--staged", "--evidence-stdin", "--require-evidence", raw=evidence, code=1)
            self.assertEqual(changed["status"], "blocked")
            git("mv", name.name, "guide.md")
            git("commit", "-qm", "move")
            result = self.cli(*common, "--base", base)
            self.assertEqual(result["source"], "committed")
            self.assertEqual(result["snapshot"]["head"], git("rev-parse", "HEAD"))
            self.assertEqual(result["paths_count"], 2)
            self.assertIn("boundary", result["missing"])
            self.assertIn("docs", result["missing"])
            subdir = root / "sub"
            subdir.mkdir()
            self.cli("--target", str(subdir), "--base", base, "--task", "private-1", code=2)
            self.assertFalse(git("status", "--porcelain"))


if __name__ == "__main__":
    unittest.main()
