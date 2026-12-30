"""Cases that used to pass strict checks after an input was skipped by Git."""

import unittest

from tests import test_action


class SparseCoverage(unittest.TestCase):
    setUp = test_action.ActionTests.setUp
    git = test_action.ActionTests.git
    commit = test_action.ActionTests.commit
    check = test_action.ActionTests.check

    def scope_file(self, name):
        return self.package / name

    def marked(self, path, missing=True):
        self.git(
            "update-index", "--skip-worktree", "--", path.relative_to(self.workspace).as_posix()
        )
        if missing:
            path.unlink()

    def test_sparse_docs_in_a_linked_scope(self):
        absent = self.scope_file("not here.md")
        absent.write_text("## Docs\n", encoding="utf8")
        baseline = self.commit()
        self.marked(absent)
        before = (self.workspace / ".git/index").read_bytes()
        self.check(PP_BASE=baseline)
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Sparse checkout", self.text)
        self.assertNotIn("not here.md", self.text)
        self.assertIn("not here.md", self.summary)
        self.assertIn("Sparse checkout", self.summary)
        self.assertGreater(int(self.counts["linked-tables"]), 0)
        self.check(code=2, PP_BASE=baseline, PP_FAIL_ON="findings")
        self.assertEqual(self.counts["coverage"], "partial")
        self.check(code=2, PP_FAIL_ON="conflicts")
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertEqual(before, (self.workspace / ".git/index").read_bytes())
        self.assertFalse(absent.exists())

    def test_excluded_folders_noninputs_and_other_scopes(self):
        files = [
            self.workspace / "outside.ts",
            self.scope_file(".hidden/input.ts"),
            self.scope_file("dist/compiled.js"),
            self.scope_file("ignored.test.ts"),
            self.scope_file("asset.svg"),
        ]
        for path in files:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text("", encoding="utf8")
        self.commit()
        for path in files:
            self.marked(path)
        self.check()
        self.assertEqual(self.counts["coverage"], "linked")
        self.assertNotIn("Sparse checkout", self.summary)
        self.assertNotIn("Sparse checkout", self.text)

    def test_marked_but_readable_file_and_regular_deletion(self):
        present = self.scope_file("local.ts")
        deleted = self.scope_file("ordinary.md")
        for path in (present, deleted):
            path.write_text("", encoding="utf8")
        self.commit()
        self.marked(present, missing=False)
        deleted.unlink()
        self.check()
        self.assertEqual(self.counts["coverage"], "linked")
        self.assertNotIn("Sparse checkout", self.text)

    def test_workspace_scope_and_output_limits(self):
        files = [
            self.workspace / name
            for name in ("one.mdx", "two.js", "three.vue", "four.tsx", "界面 % warning.ts")
        ]
        for path in files:
            path.write_text("", encoding="utf8")
        self.commit()
        for path in files:
            self.marked(path)
        self.check(path=".")
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("5 files", self.summary)
        self.assertIn("2 more", self.summary)
        self.assertNotIn("界面 % warning.ts", self.text)
        self.assertIn("Sparse checkout", self.summary)

    def test_sparse_without_links_is_still_uncovered(self):
        folder = self.scope_file("isolated")
        folder.mkdir()
        source = folder / "api.ts"
        source.write_text("export interface Panel { n: number }", encoding="utf8")
        self.commit()
        self.marked(source)
        self.check(path=folder.relative_to(self.workspace).as_posix())
        self.assertEqual(self.counts["coverage"], "uncovered")
        self.assertIn("Sparse checkout", self.text)
        self.assertIn("Sparse checkout", self.summary)
        self.check(
            path=folder.relative_to(self.workspace).as_posix(), code=2, PP_FAIL_ON="findings"
        )

    def test_repository_checked_out_below_the_workspace(self):
        doc = self.scope_file("missing in nested.md")
        doc.write_text("## Docs\n", encoding="utf8")
        baseline = self.commit()
        self.marked(doc)
        opts = dict(
            path=self.package.relative_to(self.temp).as_posix(),
            GITHUB_WORKSPACE=str(self.temp),
            PP_BASE=baseline,
        )
        self.check(**opts)
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Sparse checkout", self.text)
        self.assertIn("中文 docs/missing in nested.md", self.summary)
        self.assertNotIn("working tree/中文 docs/missing in nested.md", self.summary)
        self.check(code=2, PP_FAIL_ON="findings", **opts)
        self.assertFalse(doc.exists())

    def test_checkout_itself_can_be_the_scan_directory(self):
        doc = self.workspace / "missing.ts"
        doc.write_text("", encoding="utf8")
        self.commit()
        self.marked(doc)
        self.check(
            path=self.workspace.name,
            GITHUB_WORKSPACE=str(self.temp),
            PP_FAIL_ON="conflicts",
            code=2,
        )
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Sparse checkout", self.summary)

    def test_no_index_lookup_above_the_workspace(self):
        doc = self.scope_file("external.md")
        doc.write_text("", encoding="utf8")
        self.commit()
        self.marked(doc)
        self.check(path=".", GITHUB_WORKSPACE=str(self.package))
        self.assertEqual(self.counts["coverage"], "linked")
        self.assertNotIn("Sparse checkout", self.summary)

    def test_git_file_in_a_nested_checkout(self):
        doc = self.scope_file("absent.vue")
        doc.write_text("", encoding="utf8")
        self.commit()
        self.marked(doc)
        old = self.workspace / ".git"
        data = self.temp / "git data"
        old.rename(data)
        old.write_text(f"gitdir: {data.as_posix()}\n", encoding="utf8")
        self.check(
            path=self.package.relative_to(self.temp).as_posix(),
            GITHUB_WORKSPACE=str(self.temp),
        )
        self.assertEqual(self.counts["coverage"], "partial")
        self.assertIn("Sparse checkout", self.summary)

    def test_nested_links_point_to_repository_paths(self):
        sha = self.commit()
        self.check(
            path=self.package.relative_to(self.temp).as_posix(),
            GITHUB_WORKSPACE=str(self.temp),
            GITHUB_REPOSITORY="example/library",
            GITHUB_SHA=sha,
            GITHUB_SERVER_URL="https://github.com",
        )
        prefix = f"https://github.com/example/library/blob/{sha}/%E4%B8%AD%E6%96%87%20docs/"
        self.assertIn(prefix + "chip/types.ts#L5", self.summary)
        self.assertNotIn("working%20tree", self.summary)
        self.assertIn("file=中文 docs/", self.text)
        self.assertNotIn("file=working tree/", self.text)

    def test_baseline_does_not_use_parent_repository_outside_workspace(self):
        sha = self.commit()
        self.check(code=2, path=".", GITHUB_WORKSPACE=str(self.package), PP_BASE=sha)
        self.assertIn("Git checkout inside the workspace", self.text)
        self.assertFalse(self.counts)
