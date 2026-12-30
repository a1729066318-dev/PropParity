"""Check the Windows reader against real scanner output on every platform."""

import copy
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from propparity.crosscheck import scan
from propparity.delta import findings
from scripts.windows import present

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
DEMO = EXAMPLES / "fixtures" / "vue"


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pager = scan(DEMO)
        cls.original = scan(EXAMPLES)

    def read(self, data, status=0):
        copy_before = copy.deepcopy(data)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(present(data), status)
        self.assertEqual(copy_before, data)
        return output.getvalue()

    def test_shared_anchor_is_shown_once(self):
        self.assertEqual(len(list(findings(self.pager))), 4)
        text = self.read(self.pager)
        self.assertIn("共 4 条提示，合并重复项后显示 3 条", text)
        self.assertEqual(text.count("pageSize"), 3)
        self.assertEqual(text.count("pager/Pager.vue#L8"), 3)
        for lang in ("en", "zh", "fr"):
            self.assertEqual(text.count(f"pager/{lang}.md#L7"), 1)

    def test_different_values_on_same_line_are_retained(self):
        report = copy.deepcopy(self.pager)
        rows = [
            item
            for page, _, item in findings(report)
            if page["paths"][item["check_side"]] == "pager/en.md"
        ]
        self.assertEqual(len(rows), 2)
        rows[-1]["observed"] = "31"
        text = self.read(report)
        self.assertEqual(text.count("pager/en.md#L7"), 2)
        self.assertIn("31", text)
        self.assertNotIn("合并重复项", text)

    def test_callback_only_shows_checked_document_but_shared_spelling_shows_both(self):
        text = self.read(self.original)
        callback = text.split("◆ 回调参数顺序不同")[1].split("◆")[0]
        self.assertIn("chip/zh.md#L7", callback)
        self.assertNotIn("chip/en.md", callback)
        shared = text.split("◆ 两份表与源码的写法可能不同")[1].split("◆")[0]
        self.assertIn("chip/en.md#L", shared)
        self.assertIn("chip/zh.md#L", shared)

    def test_missing_and_empty_results_remain_distinct(self):
        empty = copy.deepcopy(self.pager)
        for page in empty["pages"]:
            for table in page["tables"]:
                table["findings"] = []
        empty["summary"].update(pairs_with_findings=0, finding_types={})
        self.assertIn("没有触发提示", self.read(empty))
        empty["summary"].update(linked_tables=0, linked_pairs=0, parse_errors=1)
        text = self.read(empty, 2)
        self.assertIn("没有匹配", text)
        self.assertIn("解析异常 1", text)
        self.assertNotIn("没有触发提示", text)

    def test_windows_entry_point(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-S",
                "-X",
                "utf8",
                str(ROOT / "scripts" / "windows.py"),
                str(DEMO),
            ],
            cwd=ROOT,
            capture_output=True,
            encoding="utf8",
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("pageSize"), 3)
