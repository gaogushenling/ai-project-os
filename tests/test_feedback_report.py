"""Display only the fixed review vocabulary, validated counts and the plan digest."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import feedback_report as page
import plan


def fixture():
    return {
        "demo": True, "status": "incomplete", "next_step": "run_checks", "level": "complex",
        "requires_confirmation": True, "preflight": "ready", "relay": "current", "dirty": True,
        "gates": 6, "bind": "a" * 64, "recovered": 1, "regressions": 1,
        "checks": [
            {"id": "docs", "state": "passed", "attempts": 2, "duration_ms": 0},
            {"id": "integration", "state": "missing", "attempts": 0, "duration_ms": None},
            {"id": "security", "state": "pending", "attempts": 1, "duration_ms": None},
            {"id": "review", "state": "stale", "attempts": 1, "duration_ms": 120},
            {"id": "ui", "state": "failed", "attempts": 3, "duration_ms": 2102},
        ],
    }


class Markup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.attrs = set()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.update(k for k, _ in attrs)


class FeedbackReportTests(unittest.TestCase):
    def test_localized_offline_and_no_input_mutation(self):
        record = fixture()
        original = deepcopy(record)
        for language, demo in (("zh", "模拟演示"), ("en", "Simulated demo"),
                               ("ja", "デモデータ"), ("ru", "Демонстрация")):
            with self.subTest(language=language):
                html = page.render(record, language)
                self.assertIn(f'<html lang="{language}">', html)
                self.assertIn(demo, html)
                self.assertIn('class="tag demo"', html)
                self.assertIn("1 / 5", html)
                self.assertIn(record["bind"], html)
                self.assertIn("@media print", html)
                self.assertIn("width=device-width", html)
                self.assertIn("default-src 'none'", html)
                parsed = Markup(html)
                self.assertEqual(parsed.tags.count("li"), 5)
                self.assertFalse(set(parsed.tags) & {"a", "link", "img", "form", "script", "iframe", "object"})
                self.assertFalse(parsed.attrs & {"src", "href", "srcset", "onload", "action"})
                for term in ("url(", "@import", "http:", "https:"):
                    self.assertNotIn(term, html.lower())
                self.assertNotIn(demo, page.render({**record, "demo": False}, language))
        self.assertEqual(original, record)
        self.assertEqual(page.render(record), page.render(record, "zh"))

    def test_all_planner_checks_and_actions_have_translations(self):
        self.assertEqual(set(plan.EXPECT), set(page.CHECKS))
        for catalog in (page.CHECKS, page.ACTIONS, page.LABELS):
            for values in catalog.values():
                self.assertEqual(len(values), len(page.LANGUAGES))
                self.assertTrue(all(value.strip() for value in values))
        record = fixture()
        record["checks"] = [dict(id=key, state="passed", attempts=1, duration_ms=1) for key in page.CHECKS]
        for index, language in enumerate(page.LANGUAGES):
            for action, names in page.ACTIONS.items():
                html = page.render({**record, "next_step": action}, language)
                self.assertIn(names[index], html)
                for labels in page.CHECKS.values():
                    self.assertIn(labels[index], html)

    def test_blockers_first_and_unknown_timing_distinct_from_zero(self):
        record = fixture()
        html = page.render(record, "en")
        keys = ("failed", "stale", "missing", "pending", "passed")
        positions = [html.index(f'class="tag {state}"') for state in keys]
        self.assertEqual(positions, sorted(positions))
        for term in ("Confirmation required", "Not timed", ">0 ms<", "2102 ms", "Uncommitted changes"):
            self.assertIn(term, html)
        no_checks = page.render({**record, "checks": [], "requires_confirmation": False}, "en")
        self.assertIn("No checks", no_checks)
        self.assertIn("Per project policy", no_checks)
        self.assertNotIn("0 / 0", no_checks)
        self.assertNotIn("<progress", no_checks)

    def test_a_formal_failure_is_visible_even_when_all_partial_checks_pass(self):
        record = fixture()
        record.update(status="stop", next_step="repair_check", formal="failed", checks=record["checks"][:1])
        html = page.render(record, "en")
        self.assertIn("1 / 1", html)
        self.assertIn("Formal verdict · <strong>Failed</strong>", html)
        self.assertNotIn("Recheck passed", html)

    def test_extra_failures_and_pending_stand_apart_from_passed_plan_and_formal_result(self):
        report = fixture()
        report.update(formal="passed", status="stop", next_step="repair_check", checks=report["checks"][:1])
        for i, lang in enumerate(page.LANGUAGES):
            without = page.render(report, lang)
            zero = {**report, "extra": {"failed": 0, "pending": 0}}
            self.assertEqual(without, page.render(zero, lang))
            self.assertNotIn(page.LABELS["extra"][i], without)
            both = {**report, "extra": {"failed": 2, "pending": 3, "raw": "private-input"}}
            html = page.render(both, lang)
            self.assertIn("1 / 1", html)
            self.assertIn(page.LABELS["extra"][i], html)
            self.assertIn(f'{page.LABELS["failed"][i]} 2 · {page.LABELS["pending"][i]} 3', html)
            self.assertNotIn("private-input", html)
            self.assertIn('class="extra failed"', html)
            pending = {**report, "status": "incomplete", "next_step": "run_checks", "extra": {"failed": 0, "pending": 1}}
            self.assertIn('class="extra pending"', page.render(pending, lang))
        for bad in (None, {}, [], {"failed": True, "pending": 0}, {"failed": 0, "pending": -1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                page.render({**report, "extra": bad})

    def test_observed_results_and_input_match_stay_separate_from_reuse_and_workspace(self):
        report = fixture()
        report.update(input_count=20, matched_inputs=20, dirty=True, status="review", next_step="review_workspace")
        report["checks"] = [
            dict(id="ui", observed_result="passed", state="pending", attempts=1, duration_ms=20),
            dict(id="native", observed_result="failed", state="pending", attempts=1, duration_ms=40),
            dict(id="contract", observed_result=None, state="missing", attempts=0, duration_ms=None),
        ]
        for i, lang in enumerate(page.LANGUAGES):
            html = page.render(report, lang)
            for label in ("observed_pass", "observed_fail", "matched", "dirty"):
                self.assertIn(page.LABELS[label][i], html)
            self.assertIn("20 / 20", html)
            self.assertIn("0 / 3", html)
            self.assertIn('max="3" value="0"', html)
            self.assertIn("19 / 20", page.render({**report, "matched_inputs": 19, "relay": "changed"}, lang))
            self.assertNotIn(page.LABELS["matched"][i], page.render(fixture(), lang))
            self.assertNotIn("0 / 0", page.render({**report, "input_count": 0, "matched_inputs": 0}, lang))
        for bad in ({"input_count": 1}, {"matched_inputs": 2}, {"input_count": 1, "matched_inputs": 2},
                    {"input_count": True, "matched_inputs": 0}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                page.render({**fixture(), **bad})
        for result in ("<private-text>", "failed", "pending"):
            with self.subTest(result=result), self.assertRaises(ValueError):
                page.render({**report, "checks": [{**report["checks"][0], "state": "passed", "observed_result": result}]})

    def test_reject_unrecognized_fields_used_in_markup_and_ignore_free_text(self):
        record = fixture()
        payload = '<script src="private-input"></script>'
        record.update(task=payload, raw=payload, paths=[payload])
        record["checks"][0].update(command=payload, location=payload)
        self.assertNotIn("private-input", page.render(record))
        for key in ("demo", "bind", "next_step", "status", "level", "preflight", "dirty", "gates",
                    "requires_confirmation", "relay", "checks", "recovered", "regressions", "formal"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                page.render({**record, key: payload})
        for key, value in (("id", payload), ("state", payload), ("state", "current"), ("attempts", -1),
                           ("duration_ms", True), ("duration_ms", 0.5)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                page.render({**record, "checks": [{**record["checks"][0], key: value}]})
        with self.assertRaises(ValueError):
            page.render({**record, "checks": record["checks"] * 2})
        with self.assertRaises(ValueError):
            page.render(record, "fr")


if __name__ == "__main__":
    unittest.main()
