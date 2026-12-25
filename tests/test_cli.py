"""Black-box CLI tests using local fixtures only."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from propparity import __version__
from propparity.cli import escape, main
from propparity.crosscheck import scan

SAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CommandTests(unittest.TestCase):
    def run_cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "propparity", *map(str, args)],
            capture_output=True,
            encoding="utf-8",
            timeout=45,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def test_version(self):
        self.assertEqual(self.run_cli("--version").stdout.strip(), "propparity " + __version__)

    def test_report(self):
        doc = json.loads(self.run_cli(SAMPLES, "--json").stdout)
        self.assertEqual(doc["version"], __version__)
        self.assertEqual(doc["summary"]["linked_pairs"], 2)
        self.assertEqual(
            doc["summary"]["finding_types"],
            {"different-name": 1, "shared-spelling-hint": 1, "callback-order": 1},
        )

    def test_conflict_exit(self):
        self.run_cli(SAMPLES, "--fail-on-conflicts", code=1)

    def test_missing_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = self.run_cli(Path(tmp) / "missing", code=2)
            self.assertIn("error:", res.stderr)
            self.assertNotIn("Traceback", res.stderr)

    def test_unlinked(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = self.run_cli(tmp, "--json", code=2)
            self.assertEqual(json.loads(res.stdout)["summary"]["linked_tables"], 0)

    def test_annotation_encoding(self):
        self.assertEqual(escape("a:b,c%2\r\nx", prop=True), "a%3Ab%2Cc%252%0D%0Ax")
        self.assertEqual(escape("a:b,c%2\nx"), "a:b,c%252%0Ax")

    def test_github(self):
        text = self.run_cli(SAMPLES, "--github").stdout
        self.assertIn("chip/zh.md,line=7,title=PropParity::callback-order:", text)
        self.assertEqual(text.count("::notice "), 2)
        self.assertEqual(text.count("::warning "), 2)

    def test_missing_node(self):
        with patch("propparity.sources.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Node.js"):
                scan(SAMPLES)

    def test_omission_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            comp = Path(tmp) / "badge"
            comp.mkdir()
            (comp / "types.ts").write_text(
                "export interface BadgeProps {label:string; size:number; count:number}",
                encoding="utf8",
            )
            data = "| Prop | Type |\n| --- | --- |\n| label | string |\n| size | number |\n"
            (comp / "en.md").write_text(data, encoding="utf8")
            (comp / "zh.md").write_text(data + "| count | number |\n", encoding="utf8")
            before = {p: p.read_bytes() for p in comp.iterdir()}
            self.run_cli(tmp, "--fail-on-conflicts")
            self.run_cli(tmp, "--fail-on-findings", code=1)
            self.assertEqual(before, {p: p.read_bytes() for p in comp.iterdir()})

    def test_cli_preserves_json_in_no_coverage_case(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([tmp, "--json", "--fail-on-findings"]), 2)
            self.assertEqual(json.loads(out.getvalue())["pages"], [])

    def test_documentation_only_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("en.md", "zh.md"):
                (Path(tmp) / name).write_text(
                    "| Prop | Type |\n| - | - |\n| label | string |", encoding="utf8"
                )
            out = self.run_cli(tmp, "--github", code=2).stdout
            self.assertIn("No source-linked tables", out)

    def test_paths_with_spaces_and_non_ascii(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "示例 docs"
            folder.mkdir()
            for path in (SAMPLES / "chip").iterdir():
                target = folder / "chip" / path.name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(path.read_bytes())
            self.assertIn("ChipProps", self.run_cli(folder, "--verbose").stdout)
