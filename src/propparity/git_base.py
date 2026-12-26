"""Read a local comparison commit without fetching, switching branches or writing files."""

import os
import re
import subprocess

from propparity.crosscheck import LIMIT, analyze, include_directory, include_file
from propparity.sources import parse


def _git(root, *args, data=None):
    # Only fixed subcommands and a validated object ID. Do not apply checkout filters.
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        cwd=root,
        input=data,
        capture_output=True,
        timeout=120,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"},
    )
    if result.returncode:
        raise ValueError(
            "Cannot read the local base commit. Check base-sha and checkout fetch-depth "
            "(use 2 for the default PR merge checkout or 0 for full history)."
        )
    return result.stdout


def scan_base(root, sha):
    """Use the same relative paths, content rules and parser on both revisions."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        raise ValueError("base-sha must be a full 40-character commit SHA.")
    # With cwd set to the scan directory, ls-tree paths are relative to it.
    tree = _git(root, "ls-tree", "-r", "-l", "-z", sha + "^{commit}")
    blobs, skipped = [], []
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, oid, size = meta.split()
        parts = path.decode("utf-8").split("/")
        if not include_file(parts[-1]) or not all(map(include_directory, parts[:-1])):
            continue
        name = "/".join(parts)
        if kind != b"blob" or mode not in (b"100644", b"100755") or int(size) > LIMIT:
            skipped.append({"path": name, "reason": "size-or-path"})
            continue
        blobs.append((name, oid, int(size)))

    docs, src = {}, []
    if blobs:
        request = b"".join(oid + b"\n" for _, oid, _ in blobs)
        result = _git(root, "cat-file", "--batch", data=request)
        offset = 0
        for name, oid, size in blobs:
            header = oid + b" blob " + str(size).encode("ascii") + b"\n"
            if not result.startswith(header, offset):
                raise ValueError("Incomplete base checkout. Check fetch-depth and sparse filters.")
            start = offset + len(header)
            end = start + size
            if result[end : end + 1] != b"\n":
                raise ValueError("Incomplete Git blob in base checkout.")
            offset = end + 1
            try:
                text = result[start:end].decode("utf-8-sig")
            except UnicodeDecodeError:
                skipped.append({"path": name, "reason": "read-error"})
                continue
            text = text.replace("\r\n", "\n").replace("\r", "\n")
            if name.lower().endswith((".md", ".mdx")):
                docs[name] = text
            else:
                src.append((name, text))
        del result
    return analyze(docs, parse(src), skipped)
