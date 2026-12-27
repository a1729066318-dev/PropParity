"""Exercise the actual isolated Action launcher against temporary checkouts."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ActionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temp = Path(directory.name)
        self.workspace = self.temp / "working tree"
        self.package = self.workspace / "中文 docs"
        shutil.copytree(ROOT / "examples", self.package)
        self.zh = self.package / "chip/zh.md"

    def git(self, *args):
        return (
            subprocess.check_output(
                ["git", *args], cwd=self.workspace, stderr=subprocess.PIPE, timeout=30
            )
            .decode()
            .strip()
        )

    def commit(self):
        if not shutil.which("git"):
            self.skipTest("Git is required for comparison tests")
        self.git("init", "-q")
        self.git("add", "--", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-qm",
            "fixture",
        )
        return self.git("rev-parse", "HEAD")

    def check(self, code=0, path="中文 docs", **kwargs):
        out = self.temp / "output"
        summary = self.temp / "summary"
        out.write_text("", encoding="utf-8")
        summary.write_text("", encoding="utf-8")
        env = {
            **os.environ,
            "GITHUB_WORKSPACE": str(self.workspace),
            "GITHUB_OUTPUT": str(out),
            "GITHUB_STEP_SUMMARY": str(summary),
            "PP_PATH": path,
            "PP_FAIL_ON": "never",
            "PP_MAX_ANNOTATIONS": "10",
            "PP_BASE": "",
            **kwargs,
        }
        res = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(ROOT / "scripts/run_action.py")],
            cwd=self.workspace,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(res.returncode, code, res.stdout + res.stderr)
        self.assertEqual(res.stderr, "")
        self.text = res.stdout
        self.counts = dict(
            line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines()
        )
        self.summary = summary.read_text(encoding="utf-8")

    def test_outputs_and_coverage(self):
        self.check()
        self.assertEqual(
            self.counts,
            {
                "findings": "3",
                "conflicts": "2",
                "existing": "0",
                "dropped": "0",
                "linked-tables": "2",
                "matched-fields": "7",
                "coverage": "linked",
            },
        )
        self.assertEqual(self.text.count(" file="), 4)
        self.assertIn("中文 docs/chip/zh.md,line=7", self.text)
        self.assertIn("中文 docs/chip/zh.md:7", self.summary)
        self.assertIn("onToggle", self.summary)

    def test_source_and_doc_links(self):
        self.check(
            GITHUB_SERVER_URL="https://github.com",
            GITHUB_REPOSITORY="org/sample",
            GITHUB_SHA="a" * 40,
        )
        self.assertIn("source 中文 docs/chip/types.ts:5", self.text)
        base = "https://github.com/org/sample/blob/" + "a" * 40 + "/%E4%B8%AD%E6%96%87%20docs/"
        self.assertIn(base + "chip/types.ts#L5", self.summary)
        self.assertIn(base + "chip/zh.md#L7", self.summary)

    def test_cap_does_not_weaken_policy(self):
        self.check(code=1, PP_FAIL_ON="conflicts", PP_MAX_ANNOTATIONS="1")
        self.assertEqual(self.text.count(" file="), 1)
        self.assertIn("::warning file=", self.text)
        self.assertEqual(self.counts["findings"], "3")
        self.check(code=1, PP_FAIL_ON="findings", PP_MAX_ANNOTATIONS="0")
        self.assertNotIn(" file=", self.text)
        self.assertEqual(self.counts["conflicts"], "2")

    def test_no_coverage_warns_and_is_distinct_from_clean(self):
        (self.workspace / "empty").mkdir()
        self.check(path="empty")
        self.assertEqual(self.counts["coverage"], "uncovered")
        self.assertIn("No source-linked tables", self.summary)
        self.check(path="empty", PP_FAIL_ON="conflicts", code=2)

    def test_partial_scan(self):
        (self.package / "bad.md").write_bytes(b"\xff")
        self.check()
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Partial scan", self.text)

    def test_parse_only_lists_sample_paths_without_reporting_skips(self):
        (self.package / "a").mkdir()
        for name in ("a/first.ts", "b.ts", "c.ts", "d.ts"):
            (self.package / name).write_text("export const bad = ;", encoding="utf-8")
        self.check(PP_MAX_ANNOTATIONS="0")
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Current scan found 4 files with parse errors", self.text)
        self.assertNotIn("skipped", self.text.lower())
        self.assertNotIn("a/first.ts", self.text)
        self.assertIn("中文 docs/a/first.ts", self.summary)
        self.assertIn("中文 docs/c.ts", self.summary)
        self.assertNotIn("中文 docs/d.ts", self.summary)
        self.assertIn("1 more", self.summary)

    def test_partial_scan_distinguishes_base_and_current(self):
        path = self.package / "old.ts"
        path.write_text("export const bad = ;", encoding="utf-8")
        base = self.commit()
        path.unlink()
        (self.package / "new.md").write_bytes(b"\xff")
        self.check(PP_BASE=base, PP_FAIL_ON="findings")
        self.assertIn("Base scan found 1 file with parse errors", self.text)
        self.assertIn("Current scan skipped 1 file", self.text)
        self.assertNotIn("Current scan found", self.text)
        self.assertNotIn("Base scan skipped", self.text)
        self.assertIn("中文 docs/old.ts", self.summary)
        self.assertIn("中文 docs/new.md", self.summary)
        self.assertEqual(self.counts["findings"], "0")
        self.assertEqual(self.counts["existing"], "3")

    def test_coverage_paths_remain_in_summary_code_spans(self):
        name = "chip ` [42%].ts"
        (self.package / name).write_text("export const bad = ;", encoding="utf-8")
        self.check()
        self.assertNotIn("42%", self.text)
        self.assertIn("`中文 docs/chip ' [42%].ts`", self.summary)
        self.assertNotIn(str(self.workspace), self.summary)

    def test_unreadable_paths_cannot_disclose_runner_directories(self):
        from propparity.action import _coverage_details

        scan = {
            "parse_errors": [],
            "skipped_files": [
                {"path": "/private/folder"},
                {"path": r"C:\private\folder"},
                {"path": "../private/folder"},
            ],
        }
        paths = next(iter(_coverage_details(scan, None, Path("src")).values()))
        self.assertNotIn("private", paths)
        self.assertEqual(paths.count("(path unavailable)"), 3)

    def test_reject_bad_inputs(self):
        for options in (
            {"path": ".."},
            {"path": str(self.temp)},
            {"path": "absent"},
            {"PP_BASE": "main"},
            {"PP_BASE": "a" * 40 + "\n"},
            {"PP_MAX_ANNOTATIONS": "-1"},
            {"PP_MAX_ANNOTATIONS": "51"},
            {"PP_FAIL_ON": "always"},
        ):
            with self.subTest(options=options):
                self.check(code=2, **options)
                self.assertIn("::error title=PropParity::", self.text)
                self.assertFalse(self.counts)

    def test_unknown_commit_is_an_error(self):
        self.commit()
        self.check(code=2, PP_BASE="f" * 40)
        self.assertIn("fetch-depth", self.text)
        self.assertFalse(self.counts)

    def test_no_imports_from_checkout_and_no_summary_markup(self):
        (self.workspace / "propparity.py").write_text("raise AssertionError()", encoding="utf-8")
        name = "chip ` [test] (folder), 40%"
        self.package.rename(self.workspace / name)
        self.check(path=name, PYTHONPATH=str(self.workspace))
        self.assertIn("(folder)%2C 40%25/chip/", self.text)
        self.assertNotIn("chip ` [test]", self.summary)

    def test_path_outside_via_link(self):
        target = self.temp / "outside"
        target.mkdir()
        link = self.workspace / "link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                self.skipTest("Creating a symlink is not available")
            # Windows runners without Developer Mode can still create NTFS junctions.
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        self.check(code=2, path="link")

    def test_subtree_and_line_shifts(self):
        # A second component outside path must not affect the comparison.
        shutil.copytree(ROOT / "examples", self.workspace / "other")
        (self.package / "ignored.test.ts").write_text("not: valid {", encoding="utf-8")
        (self.package / "broken.md").write_bytes(b"\xff")
        base = self.commit()
        self.zh.write_text("\n\n" + self.zh.read_text(encoding="utf-8"), encoding="utf-8")
        self.check(PP_BASE=base, PP_FAIL_ON="findings")
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertEqual(self.counts["existing"], "3")
        self.assertEqual(self.counts["findings"], "0")
        self.assertEqual(self.counts["dropped"], "0")
        self.assertNotIn(" file=", self.text)
        self.assertIn("| Base | 2 / 2 | 7 | 0 | 1 |", self.summary)
        self.assertEqual(self.git("rev-parse", "HEAD"), base)
        self.assertTrue(self.zh.read_text(encoding="utf-8").startswith("\n\n"))

    def test_repair_and_regression(self):
        broken = self.zh.read_text(encoding="utf-8")
        corrected = broken.replace(
            "event: MouseEvent, active: boolean", "active: boolean, event: MouseEvent"
        )
        base = self.commit()
        self.zh.write_text(corrected, encoding="utf-8")
        self.check(PP_BASE=base, PP_FAIL_ON="conflicts")
        self.assertEqual(self.counts["existing"], "2")
        self.assertEqual(self.counts["dropped"], "1")
        self.assertEqual(self.counts["findings"], "0")
        repaired = self.commit()
        self.zh.write_text(broken, encoding="utf-8")
        self.check(code=1, PP_BASE=repaired, PP_FAIL_ON="conflicts")
        self.assertEqual(self.counts["existing"], "2")
        self.assertEqual(self.counts["conflicts"], "1")
        self.assertEqual(self.text.count(" file="), 1)
        self.assertIn("onToggle", self.text)

    def test_coverage_loss_is_visible(self):
        base = self.commit()
        self.zh.unlink()
        self.check(PP_BASE=base)
        self.assertIn("Fewer tables", self.text)
        self.assertEqual(self.counts["linked-tables"], "1")
        self.assertEqual(self.counts["dropped"], "2")
