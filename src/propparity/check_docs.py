"""Compare Markdown parameter names. Offline, read-only, Python 3.10+."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULTS = {
    "default",
    "defaults",
    "defaultvalue",
    "defaultvalues",
    "默认",
    "默认值",
    "缺省值",
    "只读值",
}
TYPES = {"type", "类型", "参数类型", "数据类型"}
NAMES = {
    "property",
    "prop",
    "props",
    "name",
    "attribute",
    "parameter",
    "参数",
    "名称",
    "属性",
    "属性名",
    "参数名",
    "字段",
}
KEY = re.compile(r"[A-Za-z_][a-zA-Z0-9_.:-]*")
VERSION = re.compile(r"\s+[(*^~\x60]*v?\d+\.\d+(?:\.\d+)?[)*^~\x60]*$")


def cells(line):
    s = line.strip()
    if "|" not in s:
        return []
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [v.strip() for v in re.split(r"(?<!\\)\|", s)]


def clean(s):
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s.strip())
    return VERSION.sub("", text).strip(" \x60*~")


def _visible(text):
    fence = None
    comment = False
    for line in text.splitlines():
        token = line.lstrip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*", token):
                fence = None
            yield ""
            continue
        if comment:
            if "-->" in token:
                comment = False
            yield ""
            continue
        if token.startswith("<!--"):
            comment = "-->" not in token
            yield ""
            continue
        match = re.match(r"^(\x60{3,}|~{3,})", token)
        if match:
            fence = match[1]
            yield ""
        else:
            yield line


def extract(text):
    """Look at parameter tables only. Track uncertain rows separately."""
    lines = list(_visible(text))
    fields = {}
    tables = []
    ignored = []
    other = {}
    table = None
    for i, line in enumerate(lines):
        row = cells(line)
        if len(row) < 2:
            table = None
            continue
        sep = cells(lines[i + 1]) if i + 1 < len(lines) else []
        if len(row) == len(sep) and all(re.fullmatch(r":?-+:?", v.replace(" ", "")) for v in sep):
            header = [s.replace(" ", "").lower().strip("\x60*") for s in row]
            # Some localized tables use "Parameters" as the type heading.
            strong = bool(set(header) & DEFAULTS and set(header) & TYPES)
            weak = (
                header[0] in NAMES
                and bool(set(header) & DEFAULTS)
                and ("parameters" in header or "property" in header[1:] or "参数" in header[1:])
            )
            table = (
                {"line": i + 1, "fields": {}, "weak": weak and not strong}
                if strong or weak
                else None
            )
            if table is not None:
                tables.append(table)
            continue
        first = clean(row[0])
        if all(re.fullmatch(r":?-+:?", v.replace(" ", "")) for v in row):
            continue
        if first == "_" or not KEY.fullmatch(first):
            if table is not None:
                ignored.append(i + 1)
            continue
        if table is None:
            other.setdefault(first, []).append(i + 1)
        else:
            fields.setdefault(first, []).append(i + 1)
            table["fields"].setdefault(first, []).append(i + 1)
    return fields, tables, other, ignored


def compare(english, chinese):
    scans = (extract(english), extract(chinese))
    counts = [len(s[0]) for s in scans]
    notes = []
    diffs = []
    duplicates = []
    if min(counts):
        for j, side in enumerate(("en", "zh")):
            own, tables, _, _ = scans[j]
            opp, _, elsewhere, _ = scans[1 - j]
            for key, locs in own.items():
                if key not in opp:
                    also = elsewhere.get(key, [])
                    if also:
                        notes.append({"key": key, "side": side, "lines": locs, "other_table": also})
                    else:
                        diffs.append({"key": key, "side": side, "lines": locs})
            for t in tables:
                for key, locs in t["fields"].items():
                    if len(locs) > 1:
                        duplicates.append({"key": key, "side": side, "lines": locs})
    status = (
        "unparsed" if not min(counts) else "review" if diffs or duplicates or notes else "aligned"
    )
    return {
        "status": status,
        "fields": counts,
        "tables": [len(s[1]) for s in scans],
        "unknown_rows": [s[3] for s in scans],
        "weak_headers": [[t["line"] for t in s[1] if t["weak"]] for s in scans],
        "only": diffs,
        "duplicate_in_table": duplicates,
        "check_other_tables": notes,
    }


def check_pair(a, b):
    return compare(Path(a).read_text(encoding="utf-8-sig"), Path(b).read_text(encoding="utf-8-sig"))


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Read-only EN / ZH Markdown API table comparison. Review suggestions only."
    )
    p.add_argument("english", type=Path)
    p.add_argument("chinese", type=Path)
    p.add_argument("--json", action="store_true", help="JSON result, including unparsed rows")
    flags = p.parse_args(argv)
    try:
        if flags.english.samefile(flags.chinese):
            p.error("two different documents are required")
        r = check_pair(flags.english, flags.chinese)
    except (OSError, UnicodeError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if flags.json:
        print(json.dumps(r, ensure_ascii=True, indent=2))
    else:
        print("EN", flags.english, "ZH", flags.chinese)
        print("status", r["status"], "recognized keys", r["fields"], "tables", r["tables"])
        for kind in ("only", "duplicate_in_table", "check_other_tables"):
            for row in r[kind]:
                print(
                    kind,
                    row["key"],
                    row["side"],
                    "lines",
                    row["lines"],
                    "other",
                    row.get("other_table", "-"),
                )
        for kind in ("unknown_rows", "weak_headers"):
            if any(r[kind]):
                print(kind, r[kind])
    return {"aligned": 0, "review": 1, "unparsed": 2}[r["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
