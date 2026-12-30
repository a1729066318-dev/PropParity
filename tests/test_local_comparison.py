"""Run the installation-free CLI against disposable Git repositories."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("git"), "Git is required for local comparisons")
class LocalComparison(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repository = Path(directory.name) / "working tree"
        self.package = self.repository / "中文 docs"
        shutil.copytree(ROOT / "examples", self.package)
        self.zh = self.package / "chip/zh.md"
        self.broken = self.zh.read_text(encoding="utf8")
        self.corrected = self.broken.replace(
            "event: MouseEvent, active: boolean", "active: boolean, event: MouseEvent"
        )
        self.assertNotEqual(self.broken, self.corrected)
        self.git("init", "-q")

    def git(self, *args):
        return (
            subprocess.check_output(
                ["git", *args], cwd=self.repository, stderr=subprocess.PIPE, timeout=30
            )
            .decode()
            .strip()
        )

    def commit(self):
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

    def run_cli(self, *args, code=0):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-S",
                str(ROOT / "scripts/check.py"),
                str(self.package),
                *args,
            ],
            cwd=self.repository,
            capture_output=True,
            encoding="utf8",
            timeout=60,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def test_local_edits_do_not_reopen_old_findings(self):
        base = self.commit()
        self.zh.write_text("\n" + self.corrected, encoding="utf8")
        before = self.git("status", "--porcelain")
        r = self.run_cli("--json", "--base-sha", base, "--fail-on-findings")
        report = json.loads(r.stdout)
        comp = report["comparison"]
        self.assertEqual((comp["new"], comp["existing"], comp["dropped"]), (0, 2, 1))
        self.assertIsNone(comp["head_sha"])
        self.assertEqual(comp["base_sha"], base)
        self.assertEqual(report["summary"]["finding_types"], {})
        self.assertEqual(report["summary"]["pairs_with_findings"], 0)
        self.assertTrue(report["summary"]["linked_tables"])
        self.assertFalse(any(t["findings"] for p in report["pages"] for t in p["tables"]))
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual(self.git("rev-parse", "HEAD"), base)

    def test_two_commits_ignore_uncommitted_files_in_both_directions(self):
        broken = self.commit()
        self.zh.write_text(self.corrected, encoding="utf8")
        fixed = self.commit()
        self.zh.write_text("unrelated edit", encoding="utf8")
        (self.repository / "propparity.py").write_text("raise SystemExit(75)", encoding="utf8")
        r = self.run_cli(
            "--json", "--base-sha", fixed, "--head-sha", broken, "--fail-on-conflicts", code=1
        )
        report = json.loads(r.stdout)
        comp = report["comparison"]
        self.assertEqual((comp["new"], comp["existing"], comp["dropped"]), (1, 2, 0))
        self.assertEqual(comp["head_sha"], broken)
        self.assertEqual(report["summary"]["finding_types"], {"callback-order": 1})
        self.assertEqual(report["summary"]["pairs_with_findings"], 1)
        r = self.run_cli(
            "--github", "--base-sha", broken, "--head-sha", fixed, "--fail-on-findings"
        )
        self.assertNotIn("::warning file=", r.stdout)
        self.assertIn("0 new, 2 existing, 1 no longer reported", r.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD"), fixed)
        self.assertEqual(self.zh.read_text(encoding="utf8"), "unrelated edit")

    def test_lost_scope_is_distinct_from_a_fix(self):
        base = self.commit()
        self.zh.unlink()
        changed = self.commit()
        result = self.run_cli("--json", "--base-sha", base)
        comp = json.loads(result.stdout)["comparison"]
        self.assertEqual((comp["dropped"], comp["no_longer_linked"]), (2, 2))
        self.assertEqual(comp["newly_linked"], 0)
        reverse = self.run_cli("--json", "--base-sha", changed, "--head-sha", base)
        reverse_comp = json.loads(reverse.stdout)["comparison"]
        self.assertEqual((reverse_comp["new"], reverse_comp["newly_linked"]), (2, 2))
        self.assertEqual(reverse_comp["no_longer_linked"], 0)
        self.assertIn("2 dropped findings", self.run_cli("--base-sha", base).stdout)
        self.assertIn(
            "may predate",
            self.run_cli("--github", "--base-sha", changed, "--head-sha", base).stdout,
        )

    def test_bad_revision_is_an_error(self):
        base = self.commit()
        for args, expected in (
            (("--base-sha", "HEAD"), "40-character"),
            (("--base-sha", ""), "40-character"),
            (("--base-sha", "0" * 40), "fetch-depth"),
            (("--head-sha", base), "requires --base-sha"),
            (("--base-sha", base, "--head-sha", "main"), "head-sha"),
        ):
            with self.subTest(args=args):
                result = self.run_cli(*args, code=2)
                self.assertIn(expected, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_coverage_loss_is_visible(self):
        base = self.commit()
        shutil.rmtree(self.package)
        self.package.mkdir()
        out = self.run_cli("--github", "--base-sha", base, code=2).stdout
        self.assertIn("Fewer tables linked", out)
        self.assertIn("No source-linked tables", out)
        self.assertIn("3 no longer reported", out)

    def test_uncovered_or_partial_base_is_visible(self):
        shutil.rmtree(self.package)
        self.package.mkdir()
        invalid = self.package / "oops.ts"
        invalid.write_text("interface <<", encoding="utf8")
        base = self.commit()
        invalid.unlink()
        shutil.copytree(ROOT / "examples", self.package, dirs_exist_ok=True)
        out = self.run_cli("--base-sha", base, "--fail-on-findings", code=1).stdout
        self.assertIn("Partial base scan", out)
        self.assertIn("No source-linked tables in the base", out)
        self.assertIn("3 new, 0 existing", out)
