"""End-to-end checks for the optional project diagnostics and CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/aios.py"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name).resolve()
        self.root = self.cwd / "sample"
        self.root.mkdir()

    def call(self, *args, stdin="", code=0):
        result = subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=self.cwd,
                                capture_output=True, text=True, input=stdin, encoding="utf-8")
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(code, result.returncode, result.stderr + result.stdout)
        return result.stdout

    def target(self, name, *args, **kwargs):
        return self.call(name, "--target", str(self.root), *args, **kwargs)

    def test_interactive_initialization_preview_default_no_and_explicit_acceptance(self):
        self.target("init", "--interactive")
        self.target("init", "--interactive", stdin="\n")
        self.target("init", "--interactive", "--dry-run", stdin="yes\n")
        self.target("init", "--interactive", "--force", code=2)
        self.assertEqual([], list(self.root.iterdir()))
        entry = self.root / "AGENTS.md"
        entry.write_bytes(b"native rules\n")
        text = self.target("init", "--interactive", stdin="zh\nyes\n")
        self.assertIn("AGENTS.md", text)
        self.assertIn("bridge", text)
        self.assertEqual(b"native rules\n", entry.read_bytes())
        self.assertTrue((self.root / "docs/ai/project.json").is_file())
        self.assertFalse((self.root / ".git").exists())

    def test_budget_plans_whole_files_without_dropping_required_context(self):
        self.target("init")
        args = ("--task", "继续 CART-7 并验证部署", "--format", "json")
        original = json.loads(self.target("context", *args))
        self.assertNotIn("budget", original)
        planned = json.loads(self.target("context", *args, "--budget", "1"))
        self.assertTrue(planned["requires_confirmation"])
        self.assertEqual(original["gates"], planned["gates"])
        self.assertEqual("oversize", planned["budget"]["status"])
        self.assertTrue(planned["budget"]["oversize"])
        for f in planned["files"]:
            self.assertTrue(f["bytes"])
        paths = [p for batch in planned["budget"]["batches"] for p in batch["files"]]
        self.assertEqual([item["path"] for item in original["files"]], paths)
        limit = max((f["bytes"] + 3) // 4 for f in planned["files"])
        split = json.loads(self.target("context", *args, "--budget", str(limit)))
        self.assertEqual("split", split["budget"]["status"])
        self.assertTrue(all(b["estimated_tokens"] <= limit for b in split["budget"]["batches"]))
        entire = json.loads(self.target("context", *args, "--budget", str(original["estimated_tokens"])))
        self.assertEqual("fits", entire["budget"]["status"])
        self.target("context", *args, "--budget", "0", code=2)

    def test_handoff_cannot_append_to_an_independent_repository(self):
        self.target("init")
        logs = self.root / "docs/ai/logs"
        before = list(logs.glob("*.md"))
        (logs / ".git").mkdir()
        self.target("handoff", "--task", "APP-7", "--summary", "example", "--check", "lint",
                    "--file", "AGENTS.md", "--result", "pending", code=2)
        self.assertEqual(before, list(logs.glob("*.md")))

    def test_report_distinguishes_setup_and_evidence_and_is_private_by_default(self):
        self.target("init")
        (self.root / "sum.py").write_text("value = 42\n", encoding="utf-8")
        self.target("handoff", "--task", "CART-7", "--summary", "private-sample",
                    "--check", "python -B test_sum.py", "--file", "sum.py", "--result", "passed")
        args = ("--task", "CART-7", "--budget", "1", "--format", "json")
        first = json.loads(self.target("doctor", *args, code=1))
        self.assertEqual("unchanged", first["insights"]["handoff"]["status"])
        self.assertEqual("partial", first["status"])
        (self.root / "sum.py").write_text("value = 0\n", encoding="utf-8")
        output = self.cwd / "report.html"
        second = json.loads(self.target("doctor", *args, "--html", str(output), code=1))
        self.assertEqual("changed", second["insights"]["handoff"]["status"])
        self.assertEqual(1, second["insights"]["handoff"]["changed_count"])
        self.assertEqual("oversize", second["insights"]["context"]["status"])
        self.assertIn("profile", second["insights"])
        self.assertEqual(0, second["insights"]["memory"]["review_count"])
        html = output.read_text(encoding="utf-8")
        self.assertIn("AI Project OS", html)
        self.assertIn("需要复验", html)
        self.assertIn("Content-Security-Policy", html)
        self.assertEqual(4, html.count("<details>"))
        self.assertIn("resume --task TASK-ID --require-current", html)
        for private in ("private-sample", "sum.py", "test_sum.py", str(self.root), "<script", "https://"):
            self.assertNotIn(private, html)
        self.target("doctor", "--html", str(output), code=2)
        self.assertEqual(html, output.read_text(encoding="utf-8"))
        self.target("doctor", "--html", "report.json", code=2)
        self.assertFalse((self.cwd / "report.json").exists())

    def test_missing_project_and_old_handoff_do_not_claim_current_evidence(self):
        text = self.target("doctor", "--deep", "--format", "json", code=1)
        self.assertEqual("unavailable", json.loads(text)["insights"]["memory"]["status"])
        self.target("init", "--date", "2026-01-01")
        log = self.root / "docs/ai/logs/2026-01-01.md"
        log.write_text("- [handoff:APP-7] passed\n", encoding="utf-8")
        for task, expected in [("APP-7", "legacy"), ("APP-70", "missing")]:
            info = json.loads(self.target("doctor", "--task", task, "--format", "json", code=1))
            self.assertEqual(expected, info["insights"]["handoff"]["status"])

    def test_benchmark_calls_real_tests_and_keeps_output_out_of_the_target(self):
        report = self.cwd / "cart.html"
        result = json.loads(self.call("benchmark", "--format", "json", "--html", str(report), "--lang", "en"))
        self.assertIn("Recheck this handoff", report.read_text(encoding="utf-8"))
        report.unlink()
        self.assertEqual("fixture", result["mode"])
        states = {row["case"]: row for row in result["cases"]}
        self.assertEqual(0, states["docs-only"]["test_exit"])
        self.assertEqual(1, states["logic-change"]["test_exit"])
        self.assertEqual("changed", states["logic-change"]["evidence"])
        self.assertEqual("unchanged", states["docs-only"]["evidence"])
        self.assertEqual(0, result["checked"]["false_reuse"])
        self.assertGreater(result["history_only"]["false_reuse"], 0)
        self.assertEqual([], list(self.root.iterdir()))

    def test_paired_measurements_require_matching_runs_and_do_not_invent_tokens(self):
        file = self.cwd / "pairs.json"
        rows = []
        for i in range(2):
            for mode in ("baseline", "aios"):
                rows.append({"pair": str(i), "variant": mode, "seconds": 10 + i,
                             "correct": mode == "aios", "corrections": i, "repeated_errors": 0,
                             "completed": True})
        file.write_text(json.dumps(rows), encoding="utf-8")
        args = ("benchmark", "--pairs", str(file), "--format", "json")
        result = json.loads(self.call(*args))
        self.assertEqual(2, result["pairs"])
        self.assertEqual(10.5, result["aios"]["median_seconds"])
        self.assertEqual(0, result["baseline"]["correct"])
        self.assertEqual(2, result["aios"]["completed"])
        self.assertIsNone(result["aios"]["median_tokens"])
        for invalid in [rows[:-1], rows + rows[:1], [{**rows[0], "seconds": -1}, *rows[1:]],
                        [{**rows[0], "correct": "false"}, *rows[1:]]]:
            file.write_text(json.dumps(invalid), encoding="utf-8")
            self.call(*args, code=2)
