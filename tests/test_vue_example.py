"""Keep the offline tutorial and its counts reproducible from the source archive."""

import unittest
from pathlib import Path

from propparity.cli import display_rows, findings
from propparity.crosscheck import analyze, discover, parse, scan

DEMO = Path(__file__).resolve().parents[1] / "examples" / "fixtures" / "vue"


class VueExample(unittest.TestCase):
    def test_three_pages_share_one_anchor(self):
        result = scan(DEMO)
        summary = result["summary"]
        self.assertEqual(summary["linked_tables"], 2)
        self.assertEqual(summary["default_checks"], 8)
        self.assertEqual(summary["finding_types"], {"default-value": 4})
        rows = list(display_rows(findings(result)))
        self.assertEqual(len(rows), 3)
        for page, _, item in rows:
            self.assertEqual(item["field"], "pageSize")
            self.assertEqual(item["source"], ["pager/Pager.vue", 8])
            self.assertEqual(item["check_line"], 7)
            self.assertEqual(item["observed"], "20")
            self.assertEqual(item["expected"], "50")
            self.assertTrue(page["paths"][item["check_side"]].startswith("pager/"))

    def test_corrected_documentation_keeps_coverage(self):
        docs, sources, skipped = discover(DEMO)
        self.assertEqual(skipped, [])
        fixed = {path: body.replace("`20`", "`50`") for path, body in docs.items()}
        self.assertEqual(len(fixed), 3)
        result = analyze(fixed, parse(sources))
        self.assertEqual(result["summary"]["default_checks"], 8)
        self.assertEqual(list(findings(result)), [])
