"""Combined type/default columns are parsed only when layout and syntax agree."""

import unittest

from propparity.markdown_api import tables
from tests.test_contracts import compare


def page(header="Type `(Default)`", cell="boolean `(false)`"):
    return (
        "## Chip Props\n"
        f"| Prop | {header} | Notes |\n"
        "| --- | --- | --- |\n"
        f"| open | {cell} | status |\n"
    )


def first(text):
    return tables(text)[0]["rows"][0]


class CombinedTables(unittest.TestCase):
    def test_english_and_localized_headers(self):
        for header in ("Type `(Default)`", "Type`(Default)`", "类型（默认值）", "型 (初期値)"):
            with self.subTest(header=header):
                row = first(page(header, "`number` `（-1.200）`"))
                self.assertEqual((row["type"], row["literal"]), ("`number`", "-1.2"))

    def test_skip_ambiguous_or_unaligned_layouts(self):
        for text in (
            page("Type"),
            page("Type (Default）"),
            page("Type`(Default)"),
            page().replace("Notes", "Type"),
            page().replace("Notes", "只读值"),
            page().replace("status", "x | y"),
            page().replace("status |", ""),
            page(cell="number (360px)"),
            page(cell="boolean`(false)`"),
            page(cell="string (false)"),
        ):
            with self.subTest(text=text):
                self.assertIsNone(first(text)["literal"])

    def test_unknown_first_column_is_not_an_api_table(self):
        self.assertEqual(tables(page().replace("Prop |", "Description |")), [])

    def test_prefer_explicit_default_column(self):
        text = page().replace("Notes", "Default").replace("status", "true")
        self.assertEqual(first(text)["literal"], "true")
        self.assertIsNone(first(text.replace("true", "unknown"))["literal"])

    def test_report_only_the_side_with_the_wrong_default(self):
        code = "interface ChipProps {open?:boolean}\nfunction Chip({open=true}:ChipProps){}"
        zh = page("类型`(默认值)`", "boolean (true)").replace("Prop |", "属性 |")
        report, hints = compare(code, page(), zh)
        self.assertEqual(report["summary"]["default_checks"], 2)
        self.assertEqual(report["summary"]["type_checks"], 2)
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["kind"], "default-value")
        self.assertEqual(hints[0]["check_line"], 4)
        self.assertEqual((hints[0]["observed"], hints[0]["expected"]), ("false", "true"))

    def test_both_locales_can_agree_on_the_same_wrong_value(self):
        code = "interface ChipProps {open?:boolean}\nfunction Chip({open=true}:ChipProps){}"
        report, hints = compare(code, page())
        self.assertEqual(report["summary"]["finding_types"], {"default-value": 2})
        self.assertEqual({item["check_side"] for item in hints}, {0, 1})
