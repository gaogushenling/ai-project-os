"""Offline outcome reports use only aggregate data and a fixed multilingual vocabulary."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import insights
import metrics
import outcome_report


class Visible(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = set()
        self.parts = []
        self.style = False
        self.feed(html)
        self.close()
        self.text = " ".join(self.parts)

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.style = tag == "style"

    def handle_endtag(self, tag):
        self.style = False

    def handle_data(self, data):
        if not self.style:
            self.parts.append(data)


def fixture(**options):
    return insights.insights(metrics.demo_rows(), "demo", **options)


class OutcomeReportTests(unittest.TestCase):
    def test_four_languages_and_print_without_external_resources(self):
        report = fixture()
        original = deepcopy(report)
        for lang, label in (("zh", "模拟演示"), ("en", "Simulated demo"),
                            ("ru", "Демонстрация"), ("ja", "デモデータ")):
            with self.subTest(lang=lang):
                page = outcome_report.render(report, lang)
                readable = Visible(page)
                self.assertIn(f'<html lang="{lang}">', page)
                self.assertIn(label, readable.text)
                self.assertIn("@media print", page)
                self.assertIn("width=device-width", page)
                self.assertIn("default-src 'none'", page)
                self.assertFalse(readable.tags & {"script", "a", "img", "link", "iframe", "form", "object"})
                for forbidden in ("url(", "https:", "http:", "@import", "sample-1", "demo-1", "format", "stale"):
                    self.assertNotIn(forbidden, page)
                for period in ("current", "previous"):
                    for name in ("window_sha256", "history_sha256", "start", "end"):
                        self.assertIn(report[period][name], readable.text)
                for pair in ("1 / 2", "1 / 3", "3 / 4"):
                    self.assertIn(pair, readable.text)
        self.assertEqual(outcome_report.render(report), outcome_report.render(report, "zh"))
        self.assertEqual(original, report)
        with self.assertRaises(ValueError):
            outcome_report.render(report, "fr")

    def test_missing_and_insufficient_are_not_zero_or_passed(self):
        for kind, label in (("observed", "Observed tasks"), ("replay", "Historical replay")):
            report = insights.insights([], kind, until="2026-03-06", limits={"repeat_error": 0.15})
            page = Visible(outcome_report.render(report, "en")).text
            for text in (label, "No sample", "Insufficient data", "No readings", "≤ 15%"):
                self.assertIn(text, page)
            self.assertNotIn("0%", page)
            self.assertNotIn("0 / 0", page)
            self.assertNotIn("0 tokens", page)
        page = Visible(outcome_report.render(fixture(), "en")).text
        self.assertIn("33.33%", page)
        self.assertIn("Pending 1", page)
        self.assertIn("Metered records 3 / 4", page)
        self.assertIn("Cost unknown", page)
        self.assertNotIn("Improved", page)

    def test_comparison_and_threshold_have_separate_statuses(self):
        report = fixture(days=2, minimum=1, limits={"first_pass": 0.75, "repeat_error": 0.2,
                                                 "recovery": 0.999999999})
        page = outcome_report.render(report, "en")
        fields = [Visible(part.split("</article>")[0]).text for part in page.split("<article>")[1:]]
        self.assertEqual(3, len(fields))
        for text in ("Improved", "+100 pp", "≥ 75%", "Met", "0 / 1"):
            self.assertIn(text, fields[0])
        for text in ("Worse", "+50 pp", "≤ 20%", "Missed", "Lower is better"):
            self.assertIn(text, fields[1])
        for text in ("Improved", "+50 pp", "≥ 99.9999999%", "Met"):
            self.assertIn(text, fields[2])
        self.assertEqual(6, page.count('class="track"'))

    def test_exact_micros_source_separation_and_measured_zero(self):
        rows = metrics.demo_rows()
        rows[0]["usage"].update(source="provider", currency="USD", cost_micros=1)
        rows[1]["usage"].update(source="client", currency="EUR", cost_micros=0)
        rows[2]["usage"].update(source="goal", tokens=0)
        rows[3]["usage"] = {"id": "demo-4", "source": "provider", "currency": "USD",
                            "tokens": 20, "cost_micros": 1_000_000}
        report = insights.insights(rows, kind="demo")
        page = Visible(outcome_report.render(report, "en")).text
        for text in ("USD 1.000001", "EUR 0.00", "Cost recorded 2 / 2", "Cost recorded 0 / 1", "Cost unknown",
                     "Client", "Provider", "Goal", "120", "200", "Metered records 4 / 4"):
            self.assertIn(text, page)
        self.assertNotIn("320 tokens", page)
        self.assertNotIn("300 tokens", page)

    def test_display_rounding_cannot_hide_a_failure_or_a_repeat(self):
        report = fixture()
        report["current"]["first_pass"].update(numerator=99999, denominator=100000, rate=0.99999)
        report["current"]["repeat_error"].update(numerator=1, denominator=100000, rate=0.00001)
        page = Visible(outcome_report.render(report, "en")).text
        self.assertIn("> 99.99%", page)
        self.assertIn("< 0.01%", page)

    def test_never_includes_free_text_or_embeds_unsafe_values(self):
        report = fixture()
        payload = "<script>private</script>"
        report["actions"].append(payload)
        report["checks"]["raw"] = payload
        report["current"]["usage"]["by_source"][payload] = {"id": payload}
        report["current"]["first_pass"]["raw"] = payload
        self.assertNotIn(payload, outcome_report.render(report))
        for key in ("window_sha256", "history_sha256", "start", "end"):
            bad = deepcopy(report)
            bad["previous"][key] = payload
            with self.assertRaises(ValueError):
                outcome_report.render(bad)
        report["current"]["usage"]["by_source"]["client"]["cost_by_currency"][payload] = {
            "micros": 1, "measurements": 1,
        }
        with self.assertRaises(ValueError):
            outcome_report.render(report)


if __name__ == "__main__":
    unittest.main()
