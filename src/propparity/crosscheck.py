"""Offline cross-check of language variants of Markdown parameter tables against TS/Vue props."""

from __future__ import annotations

import difflib
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from propparity import __version__ as VERSION
from propparity.contracts import Contracts
from propparity.markdown_api import groups, hyphen_to_camel, keys, pair_tables, tables
from propparity.sources import EXT, Index, parse, public_key

SKIP = {
    "node_modules",
    "vendor",
    "dist",
    "build",
    "coverage",
    "generated",
    "__tests__",
    "test",
    "tests",
    "__snapshots__",
    "snapshots",
    "__demo__",
    "__mocks__",
    "fixtures",
    "benchmark",
    "storybook-static",
    "playground",
}
LIMIT = 2 * 1024 * 1024


def include_directory(name):
    return not name.startswith(".") and name.lower() not in SKIP


def include_file(name):
    return (
        not name.startswith(".")
        and not any(part in name for part in (".test.", ".spec.", ".stories."))
        and not name.endswith(".min.js")
        and name.lower().endswith(EXT + (".md", ".mdx"))
    )


def discover(root):
    docs = {}
    src = []
    ignored = []

    def record(err):
        ignored.append({"path": str(err.filename), "reason": "unreadable"})

    for base, ds, fs in os.walk(root, followlinks=False, onerror=record):
        folder = Path(base)
        ds[:] = sorted(
            d
            for d in ds
            if include_directory(d)
            and not (folder / d).is_symlink()
            and not getattr(folder / d, "is_junction", lambda: False)()
        )
        for f in sorted(fs):
            if not include_file(f):
                continue
            p = folder / f
            path = p.relative_to(root).as_posix()
            try:
                if (
                    p.is_symlink()
                    or not p.is_file()
                    or not p.resolve().is_relative_to(root)
                    or p.stat().st_size > LIMIT
                ):
                    ignored.append({"path": path, "reason": "size-or-path"})
                    continue
                text = p.read_text(encoding="utf-8-sig")
            except (UnicodeError, OSError):
                ignored.append({"path": path, "reason": "read-error"})
                continue
            if f.lower().endswith((".md", ".mdx")):
                docs[path] = text
            else:
                src.append((path, text))
    return docs, src, ignored


def lookup(t):
    idx = defaultdict(list)
    for row in t["rows"]:
        idx[row["key"]].append(row)
    return idx


def assess(t, u, values):
    """Do not treat a failed lookup as a removed API."""
    paired = [t["rows"], u["rows"]]
    maps = lookup(t), lookup(u)
    findings = []
    unverified = []
    for side, rows in enumerate(paired):
        own, other = maps[side], maps[1 - side]
        opposite = paired[1 - side]
        for i, r in enumerate(rows):
            key = r["key"]
            if key in other or key not in values:
                continue
            record = {"field": r["raw"], "side": side, "doc_line": r["line"], "source": values[key]}
            if len(own[key]) != 1:
                unverified.append(dict(**record, reason="duplicate-anchor"))
                continue
            if len(rows) == len(opposite) and i < len(opposite):
                x = opposite[i]
                bad = x["key"]
                dup = len(other[bad]) > 1 and len(own.get(bad, [])) == 1
                unknown = bad not in values and bad not in own
                ratio = difflib.SequenceMatcher(a=key.lower(), b=bad.lower()).ratio()
                # Require ordered support from the rest of the table, not just equal lengths.
                equal = sum(a["key"] == b["key"] for a, b in zip(rows, opposite))
                context = equal >= 1 and equal >= 0.45 * len(rows)
                adjacent = any(
                    0 <= j < len(rows) and rows[j]["key"] == opposite[j]["key"]
                    for j in (i - 1, i + 1)
                )
                if context and (
                    dup or unknown and (ratio >= 0.75 or adjacent and ratio >= 0.65 and equal >= 3)
                ):
                    findings.append(
                        dict(
                            **record,
                            kind="repeated-name" if dup else "different-name",
                            check_side=1 - side,
                            check_line=x["line"],
                            observed=x["raw"],
                        )
                    )
                    continue
            findings.append(dict(**record, kind="possible-omission", check_side=1 - side))
        for key, rows_match in own.items():
            if key not in other and key not in values:
                if any(
                    k.get("check_side") == side and k.get("check_line") == rows_match[0]["line"]
                    for k in findings
                ):
                    continue
                unverified.append(
                    {
                        "field": rows_match[0]["raw"],
                        "side": side,
                        "doc_line": rows_match[0]["line"],
                        "reason": "no-declaration",
                    }
                )
    used = {(x.get("check_side"), x.get("check_line")) for x in findings if "check_line" in x}
    unverified = [x for x in unverified if (x["side"], x["doc_line"]) not in used]
    free = sorted(values.keys() - (maps[0].keys() | maps[1].keys()))
    for k in sorted(maps[0].keys() & maps[1].keys()):
        if k in values or len(k) < 7:
            continue
        options = difflib.get_close_matches(k, free, n=2, cutoff=0.80)
        if len(options) == 1 and options[0] not in {maps[0][k][0]["raw"], maps[1][k][0]["raw"]}:
            name = options[0]
            # A kebab-case data-* or aria-* binding may already be valid.
            if k.startswith(("data-", "aria-")) and hyphen_to_camel(k) == name:
                continue
            findings.append(
                {
                    "kind": "shared-spelling-hint",
                    "field": name,
                    "observed": maps[0][k][0]["raw"],
                    "lines": [maps[0][k][0]["line"], maps[1][k][0]["line"]],
                    "source": values[name],
                }
            )
    return findings, unverified


def compare_order(pair, values, signatures):
    maps = [lookup(table) for table in pair]
    for name in sorted(values.keys() & maps[0].keys() & maps[1].keys()):
        src, line = values[name]
        known = signatures.get((src, line, name), [])
        if len(known) != 1 or any(len(m[name]) != 1 for m in maps):
            continue
        expected = known[0]
        rows = [m[name][0] for m in maps]
        args = [r.get("parameters") for r in rows]
        if not all(x and sorted(x) == sorted(expected) for x in args):
            continue
        for side, order in enumerate(args):
            if order != expected:
                yield {
                    "kind": "callback-order",
                    "field": name,
                    "source": values[name],
                    "check_side": side,
                    "check_line": rows[side]["line"],
                    "lines": [r["line"] for r in rows],
                    "observed": order,
                    "expected": expected,
                    "other": args[1 - side],
                }


def distinct_role(item, pair, src, index):
    """A known slot or a consumed inherited callback can resemble a different prop."""
    path, line = item["source"]
    name = src["name"]
    if path != src["file"] or len(index.by_id[path, name]) != 1:
        return
    observed = item["observed"]
    rows = [[r for r in table["rows"] if r["key"] == observed] for table in pair]
    if any(len(rs) != 1 or rs[0]["raw"] != observed for rs in rows):
        return
    cell = rows[0][0].get("type")
    if not cell or cell != rows[1][0].get("type"):
        return
    if src["kind"] == "object" and not src["partial"] and cell == "v-slot":
        role = "slot"
    elif (
        src["kind"] == "interface"
        and src["partial"]
        and re.fullmatch(r"function\([^)]*\)\s*:\s*string", cell, re.I)
    ):
        role = "callback"
    else:
        return
    evidence = [
        at
        for owner, kind, props, uses in index.by_path[path].get("roles", ())
        if owner == name and kind == role and [item["field"], line] in props
        for key, at in uses
        if key == observed
    ]
    if len(evidence) == 1:
        return dict(item, reason="distinct-api-roles", role=role, role_source=[path, evidence[0]])


def review(pair, sets, findings, unverified, deprecated=frozenset(), src=None, index=None):
    # In some translations a common table is split into several sections.
    def common(title):
        return bool(
            re.search(
                r"^(?:common|shared|公共|通用|共有)\s*(?:api|props?|属性|参数)?$", title, re.I
            )
        )

    asymmetric = common(pair[0]["title"]) != common(pair[1]["title"])
    for item in findings:
        if item["kind"] == "shared-spelling-hint":
            key = item["field"]
        else:
            key = next(
                r["key"] for r in pair[item["side"]]["rows"] if r["line"] == item["doc_line"]
            )
        if key in deprecated:
            unverified.append(dict(item, reason="deprecated-target"))
            continue
        if item["kind"] == "shared-spelling-hint" and src and index:
            if note := distinct_role(item, pair, src, index):
                unverified.append(note)
                continue
        if item["kind"] == "possible-omission":
            side = item["check_side"]
            other = [t["line"] for t in sets[side] if t is not pair[side] and key in keys(t)]
            if asymmetric or other:
                unverified.append(
                    dict(
                        item,
                        reason="different-scope" if asymmetric else "another-table",
                        other_tables=other,
                    )
                )
                continue
        yield item


def analyze(docs, asts, ignored=()):
    group, skips = groups(docs)
    index = Index(asts)
    contracts = Contracts(index)
    pages = []
    signatures = defaultdict(list)
    for blob in asts:
        for key, line, args in blob.get("parameters", []):
            signatures[(blob["path"], line, key)].append(args)
    for left, right in group:
        sets = [tables(docs[x["path"]]) for x in (left, right)]
        aligned, unpaired = pair_tables(*sets)
        page = {
            "paths": [left["path"], right["path"]],
            "languages": [left["lang"], right["lang"]],
            "component": left["component"],
            "tables": [],
            "unpaired_tables": unpaired,
            "table_counts": list(map(len, sets)),
        }
        for x, y in aligned:
            status, src, values, deprecated = index.match(left, right, x, y)
            if src:
                for tab in (x, y):
                    for item in tab["rows"]:
                        item["key"] = public_key(item["key"], values, src["kind"])
            maps = [lookup(k) for k in (x, y)]
            row = {
                "headings": [x["title"], y["title"]],
                "doc_lines": [x["line"], y["line"]],
                "status": status,
                "declaration": src,
                "ignored": [x["ignored"], y["ignored"]],
                "doc_only": [sorted(m.keys() - maps[1 - i].keys()) for i, m in enumerate(maps)],
                "repeated": [
                    {k: [v["line"] for v in items] for k, items in m.items() if len(items) > 1}
                    for m in maps
                ],
                "evidence": {},
                "findings": [],
                "unverified": [],
            }
            if src:
                row["evidence"] = {
                    k: values[k] for k in sorted(values.keys() & (maps[0].keys() | maps[1].keys()))
                }
                items, row["unverified"] = assess(x, y, values)
                row["findings"] = list(
                    review((x, y), sets, items, row["unverified"], deprecated, src, index)
                )
                row["findings"].extend(compare_order((x, y), values, signatures))
                row["findings"].extend(contracts.check(src, values, maps))
            page["tables"].append(row)
        page["status"] = (
            "matched"
            if any(t["status"] == "matched" for t in page["tables"])
            else "no-match"
            if aligned
            else "no-paired-table"
        )
        pages.append(page)
    all_tables = [t for p in pages for t in p["tables"]]
    notes = [f for t in all_tables for f in t["findings"]]
    summary = {
        "document_files": len(docs),
        "source_files": len(asts),
        "skipped_files": len(ignored),
        "pairs": len(pages),
        "unpaired_groups": len(skips),
        "comparable_pairs": sum(bool(p["tables"]) for p in pages),
        "linked_pairs": sum(p["status"] == "matched" for p in pages),
        "paired_tables": len(all_tables),
        "linked_tables": sum(t["status"] == "matched" for t in all_tables),
        "ambiguous_tables": sum(t["status"] == "ambiguous" for t in all_tables),
        "unresolved_tables": sum(t["status"] == "unresolved" for t in all_tables),
        "matched_fields": sum(len(t["evidence"]) for t in all_tables),
        "default_checks": contracts.default_checks,
        "type_checks": contracts.type_checks,
        "parse_errors": sum(bool(a["errors"]) for a in asts),
        "deferred_hints": dict(
            Counter(
                item["reason"]
                for t in all_tables
                for item in t["unverified"]
                if item["reason"]
                in ("different-scope", "another-table", "deprecated-target", "distinct-api-roles")
            )
        ),
        "pairs_with_findings": sum(any(t["findings"] for t in p["tables"]) for p in pages),
        "finding_types": dict(Counter(f["kind"] for f in notes)),
    }
    return {
        "version": VERSION,
        "summary": summary,
        "pages": pages,
        "skipped_groups": skips,
        "skipped_files": list(ignored),
        "parse_errors": [a["path"] for a in asts if a["errors"]],
    }


def scan(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a directory")
    docs, src, ignored = discover(root)
    return analyze(docs, parse(src), ignored)
