"""Git comparisons should be bounded without changing the input order."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from propparity.git_base import _batches, _git, scan_commit


class GitBatchTests(unittest.TestCase):
    def test_batch_limits_include_wire_headers_and_keep_order(self):
        items = [(str(i), b"a" * 40, size) for i, size in enumerate([0, 9, 10, 120, 123, 10])]
        batches = list(_batches(items, max_bytes=174))
        self.assertEqual([o for batch in batches for o in batch], items)
        for batch in batches:
            size = sum(len(oid + b" blob " + str(n).encode() + b"\n\n") + n for _, oid, n in batch)
            self.assertLessEqual(size, 174)
        self.assertEqual(list(_batches([])), [])

    def test_requests_contain_only_ids_and_close_on_error(self):
        ids = (b"a" * 40 + b"\n") * 128
        handles = []

        def fail(*args, stdin, input, **kwargs):
            if os.name == "nt":
                self.assertIsNone(input)
                self.assertEqual(stdin.read(), ids)
                handles.append(stdin)
            else:
                self.assertIsNone(stdin)
                self.assertEqual(input, ids)
            raise subprocess.TimeoutExpired("git", 120)

        with patch("propparity.git_base.subprocess.run", side_effect=fail):
            with self.assertRaises(subprocess.TimeoutExpired):
                _git(".", "cat-file", "--batch", side="base", data=ids)
        self.assertTrue(all(h.closed for h in handles))

    @unittest.skipUnless(shutil.which("git"), "Git is required")
    def test_large_request_with_identical_blobs_and_non_ascii_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)

            def git(*args):
                return (
                    subprocess.check_output(
                        ["git", *args], cwd=repo, stderr=subprocess.PIPE, timeout=30
                    )
                    .decode()
                    .strip()
                )

            git("init", "-q")
            for n in range(111):
                (repo / f"文档 {n}.md").write_bytes(b"no table\n")
            git("add", "--", ".")
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgSign=false",
                "commit",
                "-qm",
                "same content",
            )
            before = git("rev-parse", "HEAD")
            stats = scan_commit(repo, before)["summary"]
            self.assertEqual(stats["document_files"], 111)
            self.assertEqual(stats["skipped_files"], 0)
            self.assertEqual(git("status", "--porcelain"), "")
            self.assertEqual(git("rev-parse", "HEAD"), before)
