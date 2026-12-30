"""Read a local comparison commit without fetching, switching branches or changing the checkout."""

import os
import re
import subprocess
import tempfile
from contextlib import nullcontext

from propparity.crosscheck import LIMIT, analyze, include_directory, include_file
from propparity.sources import parse


def _git(root, *args, side, data=None):
    # Only fixed subcommands and a validated object ID. Do not apply checkout filters.
    # Windows writes pipe input before it starts the timeout wait. For larger
    # batches give Git a temporary file of object IDs. No source text goes there.
    use_file = os.name == "nt" and data is not None and len(data) > 4096
    with tempfile.TemporaryFile() if use_file else nullcontext() as stream:
        if stream is not None:
            stream.write(data)
            stream.seek(0)
        result = subprocess.run(
            ["git", "--no-replace-objects", *args],
            cwd=root,
            check=False,
            stdin=stream,
            input=None if stream is not None else data,
            capture_output=True,
            timeout=120,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"},
        )
    if result.returncode:
        if side == "index":
            raise ValueError(
                "Cannot inspect the checkout index. Check the scan path and Git setup."
            )
        raise ValueError(
            f"Cannot read the local {side} commit. Check {side}-sha and checkout fetch-depth "
            "(use 2 for the default PR merge checkout or 0 for full history)."
        )
    return result.stdout


def missing_checkout_inputs(root):
    """Report absent scan inputs marked skip-worktree, relative to the scan root."""
    data = _git(
        root,
        "--no-optional-locks",
        "-c",
        "core.fsmonitor=false",
        "ls-files",
        "-t",
        "-z",
        "--",
        ".",
        side="index",
    )
    for entry in data.split(b"\0"):
        if not entry.startswith(b"S "):
            continue
        path = entry[2:].decode("utf-8", errors="replace")
        parts = path.split("/")
        if not include_file(parts[-1]) or not all(map(include_directory, parts[:-1])):
            continue
        # A manually marked path may still be present. The disk scan covers it.
        if not os.path.lexists(root / path):
            yield path


def _batches(blobs, max_bytes=8 * 1024 * 1024):
    """Bound each raw Git response. Each input blob already has a 2 MiB limit."""
    batch = []
    total = 0
    for item in blobs:
        _, oid, size = item
        cost = len(oid) + len(str(size)) + 8 + size  # Header, body and terminating newline.
        if batch and total + cost > max_bytes:
            yield batch
            batch = []
            total = 0
        batch.append(item)
        total += cost
    if batch:
        yield batch


def scan_commit(root, sha, *, side="base"):
    """Use the same relative paths, content rules and parser on both revisions."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        raise ValueError(f"{side}-sha must be a full 40-character commit SHA.")
    # With cwd set to the scan directory, ls-tree paths are relative to it.
    tree = _git(root, "ls-tree", "-r", "-l", "-z", sha + "^{commit}", side=side)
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
    for batch in _batches(blobs):
        request = b"".join(oid + b"\n" for _, oid, _ in batch)
        result = _git(root, "cat-file", "--batch", side=side, data=request)
        offset = 0
        for name, oid, size in batch:
            header = oid + b" blob " + str(size).encode("ascii") + b"\n"
            if not result.startswith(header, offset):
                raise ValueError("Incomplete Git checkout. Check fetch-depth and sparse filters.")
            start = offset + len(header)
            end = start + size
            if result[end : end + 1] != b"\n":
                raise ValueError("Incomplete Git blob in commit.")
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
