"""Match repeated findings across revisions without depending on line numbers."""

import json
from collections import Counter, defaultdict

from propparity.markdown_api import field, hyphen_to_camel


def findings(report):
    for page in report["pages"]:
        for table in page["tables"]:
            for finding in table["findings"]:
                yield page, table, finding


def locations(page, table, item):
    """Return stable file/line positions, including both sides of a shared typo."""
    if item["kind"] == "shared-spelling-hint":
        return list(zip(page["paths"], item["lines"]))
    side = item["check_side"]
    return [(page["paths"][side], item.get("check_line", table["doc_lines"][side]))]


def _scope(page, table):
    declaration = table["declaration"]
    return declaration["file"], declaration["name"], tuple(sorted(page["paths"]))


def _unique_sections(report, excluded):
    # Include clean tables too. A repair there can coincide with a regression elsewhere.
    sections = {}
    for page in report["pages"]:
        for table in page["tables"]:
            if not table["declaration"]:
                continue
            scope = _scope(page, table)
            if excluded is None:
                titles = table.get("headings", ())
                if not any(titles):
                    continue
                marker = tuple(sorted(zip(page["paths"], titles)))
            else:
                marker = frozenset(table.get("evidence", ())) - excluded[scope]
                if len(marker) < 2:
                    continue
            key = scope, marker
            sections[key] = None if key in sections else id(table)
    return sections


def _stable_sections(current, baseline):
    # Never use a disputed field to identify its own table, even on the clean side.
    excluded = defaultdict(set)
    for report in (current, baseline):
        for page, table, item in findings(report):
            name = item["field"]
            if parsed := field(name):
                name = parsed[1]
            excluded[_scope(page, table)].update((name, hyphen_to_camel(name)))
    matched = {}
    # Reserve unique matching titles before trying unique sets of linked fields.
    for skip in (None, excluded):
        left = _unique_sections(current, skip)
        right = _unique_sections(baseline, skip)
        for key in left.keys() & right.keys():
            a, b = left[key], right[key]
            if a and b and a not in matched and b not in matched:
                matched[a] = matched[b] = key
    return matched


def _identity(page, table, item, stable):
    declaration = table["declaration"]
    values = {key: item[key] for key in ("observed", "expected") if key in item}
    return (
        tuple(sorted(page["paths"])),
        tuple(sorted(path for path, _ in locations(page, table, item))),
        declaration["file"],
        declaration["name"],
        stable.get(id(table)),
        item["kind"],
        item["field"],
        item["source"][0],
        json.dumps(values, sort_keys=True),
    )


def partition(current, baseline):
    """Return new, existing and dropped occurrences, in scan order on each side."""
    stable = _stable_sections(current, baseline)
    old = [(_identity(*row, stable), row) for row in findings(baseline)]
    available = Counter(key for key, row in old)
    new, existing = [], []
    for row in findings(current):
        key = _identity(*row, stable)
        if available[key]:
            existing.append(row)
            available[key] -= 1
        else:
            new.append(row)
    dropped = []
    for key, row in reversed(old):
        if available[key]:
            dropped.append(row)
            available[key] -= 1
    return new, existing, dropped[::-1]


def new_findings(current, baseline, sha, head_sha):
    """Keep the current coverage and filter findings in this fresh scan in place."""
    new, existing, dropped = partition(current, baseline)
    keep = {id(item) for _, _, item in new}
    for page in current["pages"]:
        for table in page["tables"]:
            table["findings"] = [item for item in table["findings"] if id(item) in keep]
    summary = current["summary"]
    summary["pairs_with_findings"] = sum(
        any(table["findings"] for table in page["tables"]) for page in current["pages"]
    )
    summary["finding_types"] = dict(Counter(item["kind"] for _, _, item in new))
    current["comparison"] = {
        "base_sha": sha,
        "head_sha": head_sha,
        "new": len(new),
        "existing": len(existing),
        "dropped": len(dropped),
        "base_summary": baseline["summary"],
    }
    return current
