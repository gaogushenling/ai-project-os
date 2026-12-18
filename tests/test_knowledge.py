"""Knowledge checks work on a real initialized project without changing its files."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import init_project_os
import knowledge


class KnowledgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        init_project_os.initialize(self.root, date="2026-01-01", lang="ru")
        self.project = self.root / knowledge.PROJECT
        doc = knowledge.read_json(self.project)
        doc.update(project={"name": "Store", "summary": "Order totals"}, quality_gates=["Run checkout checks"])
        doc["fact_sources"].update(requirements=["docs/terms.md"], operations=["AGENTS.md"])
        self.project.write_text(json.dumps(doc), encoding="utf-8")
        self.source = self.root / "docs/terms.md"
        self.source.write_bytes(b"Do not copy this private source")
        self.term = {"id": "promo", "kind": "concept", "scope": "payment", "key": "discount",
                     "summary": "Before tax", "source": "docs/terms.md", "signals": ["coupon"]}
        self.rule = {"id": "rule-a", "kind": "rule", "scope": "cart", "key": "rounding",
                     "summary": "At checkout", "source": "docs/terms.md"}

    def cli(self, *args, code=0):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", ROOT / "scripts/aios.py", "knowledge", *args],
                           cwd=self.root, encoding="utf-8", capture_output=True)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout

    def inspect(self, *entries, **options):
        return knowledge.build(self.root, data={"schema_version": 1, "entries": list(entries)}, **options)

    def test_existing_project_without_plan_and_saved_language(self):
        # Never auto-read an unrequested plan or reproduce the text of a referenced document.
        (self.root / "docs/ai/knowledge.json").write_text("invalid", encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        report = json.loads(self.cli("--strict"))
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["entries"], [])
        self.assertTrue(report["advisory_only"])
        self.assertEqual(report["project"]["quality_gates"], 1)
        wiki = self.cli("--format", "markdown")
        self.assertIn("Вики проекта", wiki)
        self.assertIn("docs/terms.md", wiki)
        self.assertIn("Критерии приёмки 1", wiki)
        self.assertNotIn("private source", wiki)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.source.unlink()
        self.assertIn("missing_file", self.cli("--strict", code=1))

    def test_compound_tasks_keep_all_matched_gates_and_route_names(self):
        for task in ("fix and test", "修复并验证后部署", "develop then verify"):
            with self.subTest(task=task):
                report = knowledge.build(self.root, task=task)
                for key in ("develop", "verify"):
                    self.assertIn(key, report["routes"])
                    self.assertTrue(knowledge.relay.RELAY_GATES[key] <= set(report["gates"]))
                self.assertEqual(report["requires_confirmation"], "部署" in task)
        self.assertEqual(["verify"], knowledge.build(self.root, task="verify")["routes"])
        self.assertNotIn("verify", knowledge.build(self.root, task="reverify")["routes"])
        self.assertTrue(knowledge.build(self.root, failures=["operate and fix"])["requires_confirmation"])
        # Even if a route is damaged, a second matching action must not hide its missing gates.
        path = self.root / knowledge.context.ROUTES
        doc = knowledge.read_json(path)
        doc["routes"]["verify"]["gates"] = []
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(ValueError):
            knowledge.build(self.root, task="fix and test")

    def test_route_and_failure_preserve_mandatory_files_gates_and_approval(self):
        other = {**self.term, "id": "unrelated", "key": "freight", "signals": [], "source": "docs/no.md"}
        report = self.inspect(self.term, self.rule, other, task="fix coupon", failures=["rounding"],
                              routes=["operate"], budget=1)
        self.assertEqual(report["status"], "ready")
        self.assertEqual([r["matched_by"] for r in report["entries"]], ["task", "failure"])
        self.assertTrue({"develop", "verify", "operate"} <= set(report["routes"]))
        self.assertTrue(report["requires_confirmation"])
        self.assertTrue(report["gates"])
        self.assertEqual(report["supplemental_files"], ["docs/terms.md"])
        self.assertEqual(report["required_files"][:4], list(knowledge.context.ENTRY))
        order = [f for b in report["budget"]["batches"] for f in b["files"]]
        self.assertEqual(order, report["required_files"] + report["supplemental_files"])
        self.assertTrue(report["budget"]["oversize"])
        routes = self.root / knowledge.context.ROUTES
        doc = knowledge.read_json(routes)
        doc["routes"]["develop"]["gates"] = []
        routes.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.inspect(self.term, task="fix coupon")

    def test_references_cycles_competing_definitions_and_exact_scope(self):
        term = {**self.term, "requires": ["rule-a", "missing"]}
        rule = {**self.rule, "requires": ["promo"]}
        peer = {**self.rule, "id": "rule-b", "scope": "CART"}
        outside = {**peer, "id": "rule-c", "summary": "Round down", "scope": "stock"}
        report = self.inspect(term, rule, peer, outside, task="coupon")
        self.assertEqual([r["id"] for r in report["entries"]], ["promo", "rule-a", "rule-b"])
        self.assertEqual({g["code"] for g in report["gaps"]}, {"missing_entry", "duplicate"})
        self.assertEqual(report["gaps"][0]["required_by"], ["promo"])
        peer["summary"] = "Round each line"
        report = self.inspect(self.rule, peer, outside, required=["rule-a"])
        self.assertEqual(report["gaps"], [{"item": "rule-a, rule-b", "code": "conflict"}])
        self.assertEqual(self.inspect(term, task="freight")["gaps"][0]["code"], "no_match")
        self.assertIn("missing_entry", self.cli("--require", "absent", "--strict", code=1))

    def test_detect_drift_expiry_and_incomplete_records(self):
        pin = hashlib.sha256(self.source.read_bytes()).hexdigest()
        term = {**self.term, "sha256": pin, "expires": "9999-12-31"}
        self.assertEqual(self.inspect(term)["status"], "ready")
        self.source.write_bytes(b"Revised policy")
        term["expires"] = "2000-01-01"
        rule = {k: v for k, v in self.rule.items() if k not in ("summary", "source")}
        report = self.inspect(term, rule)
        self.assertNotEqual(report["entries"][0]["source_sha256"], pin)
        self.assertEqual({g["code"] for g in report["gaps"]}, {"changed", "expired", "undefined", "no_source"})

    def test_validate_untrusted_input(self):
        for fields in ({"source": "../outside"}, {"source": "docs/.env"}, {"source": "C:/keys.txt"},
                       {"summary": "Bearer forbidden"}, {"scope": "\n"}, {"sha256": "123"},
                       {"expires": "2099-02-30"}, {"requires": "oops"}, {"signals": [None]}, {"run": "x"}):
            with self.subTest(fields=fields), self.assertRaises((ValueError, TypeError)):
                self.inspect({**self.term, **fields})
        with self.assertRaises(ValueError):
            self.inspect(self.term, self.term)
        plan = self.root / "plan.json"
        plan.write_text('{"schema_version":1,"entries":[],"entries":[]}', encoding="utf-8")
        self.cli("--plan", plan, code=2)
        self.cli("--demo", "--target", self.root, code=2)
        self.cli("--budget", "0", code=2)

    def test_reject_linked_source(self):
        entry = {**self.term, "source": "docs/linked.md"}
        try:
            (self.root / entry["source"]).hardlink_to(self.source)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            self.inspect(entry)

    def test_markdown_escapes_fields_and_demo_reports_review_in_four_languages(self):
        plan = {"schema_version": 1, "entries": [{**self.term, "summary": "A|B <img> [x](file)"}]}
        (self.root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        wiki = self.cli("--format", "markdown", "--plan", "plan.json", "--lang", "en", "--strict")
        self.assertIn("A&#124;B", wiki)
        self.assertNotIn("<img>", wiki)
        self.assertNotIn("[x]", wiki)
        for lang, title in (("zh", "项目知识"), ("en", "Project Wiki"), ("ja", "プロジェクト Wiki"),
                            ("ru", "Вики проекта")):
            wiki = self.cli("--demo", "--format", "markdown", "--lang", lang, "--strict", code=1)
            self.assertIn(title, wiki)
            self.assertIn("tax-rate", wiki)
            self.assertIn("round-once, legacy", wiki)
