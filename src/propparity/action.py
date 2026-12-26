"""GitHub Actions adapter. Inputs come from the composite step's environment."""

import os
import re
import subprocess
import sys
from itertools import islice
from pathlib import Path
from urllib.parse import quote

from propparity.cli import CONFLICTS, annotations, describe, escape, findings, locations
from propparity.crosscheck import scan
from propparity.delta import partition
from propparity.git_base import scan_base


def _options():
    workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    path = Path(os.environ.get("PP_PATH") or ".")
    if path.anchor or ".." in path.parts:
        raise ValueError("path must be a relative directory inside the checkout.")
    root = (workspace / path).resolve(strict=True)
    if not root.is_relative_to(workspace) or not root.is_dir():
        raise ValueError("Scan directory must be inside the checkout.")
    policy = os.environ.get("PP_FAIL_ON", "never")
    if policy not in ("never", "conflicts", "findings"):
        raise ValueError("fail-on must be never, conflicts or findings.")
    limit = os.environ.get("PP_MAX_ANNOTATIONS", "10")
    if not re.fullmatch(r"[0-9]{1,2}", limit) or int(limit) > 50:
        raise ValueError("max-annotations must be an integer from 0 through 50.")
    return root, root.relative_to(workspace), policy, int(limit)


def _cell(text):
    # Keep paths and API text inside a single code span in a Markdown table.
    text = " ".join(text.split()).replace("`", "'").replace("|", r"\|")
    return "`" + text[:360] + "`"


def _location(prefix, path, line):
    path = (prefix / path).as_posix()
    label = _cell(f"{path}:{line}")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    server = os.environ.get("GITHUB_SERVER_URL", "")
    sha = os.environ.get("GITHUB_SHA", "")
    if (
        re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?", server)
        and re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
        and re.fullmatch("[0-9a-f]{40}", sha)
    ):
        return f"[{label}]({server}/{repo}/blob/{sha}/{quote(path)}#L{int(line)})"
    return label


def _summary(counts, stats, base, rows, prefix, policy):
    label = "New findings" if base is not None else "Findings"
    lines = [
        "## PropParity",
        "",
        f"**{label} · {len(rows)}** · {counts['conflicts']} conflicts · "
        f"coverage `{counts['coverage']}` · fail on `{policy}`",
        "",
        "| Scan | Linked tables | Matched fields | Parse errors | Skipped files |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for title, data in (("Current", stats), ("Base", base)):
        if data is not None:
            lines.append(
                f"| {title} | {data['linked_tables']} / {data['paired_tables']} | "
                f"{data['matched_fields']} | {data['parse_errors']} | {data['skipped_files']} |"
            )
    if base is not None:
        lines.extend(
            [
                "",
                f"{counts['existing']} existing findings hidden · {counts['dropped']} no longer "
                "reported. A deleted or unmatched table can also remove a finding.",
            ]
        )
    if not stats["linked_tables"]:
        lines.extend(["", "**No source-linked tables. Check the scan path and table format.**"])
    if rows:
        lines.extend(["", "| Documentation | Finding | Source |", "| --- | --- | --- |"])
        for page, table, item in rows[:20]:
            positions = ", ".join(
                _location(prefix, path, line) for path, line in locations(page, table, item)
            )
            source = _location(prefix, *item["source"])
            lines.append(f"| {positions} | {_cell(describe(item))} | {source} |")
        if len(rows) > 20:
            lines.extend(["", f"{len(rows) - 20} more findings omitted from this preview."])
    lines.extend(["", "Only linked tables are checked. Review these suggestions in context.", ""])
    return "\n".join(lines)


def _append(variable, text):
    if filename := os.environ.get(variable):
        with open(filename, "a", encoding="utf-8", newline="\n") as out:
            out.write(text)


def run():
    root, prefix, policy, limit = _options()
    sha = os.environ.get("PP_BASE", "")
    baseline = scan_base(root, sha) if sha else None
    report = scan(root)
    stats = report["summary"]
    base = baseline["summary"] if baseline else None
    if baseline:
        rows, existing, dropped = partition(report, baseline)
    else:
        rows, existing, dropped = list(findings(report)), [], []
    # Surface conflicts before advisory hints when annotations are capped.
    rows.sort(key=lambda row: row[2]["kind"] not in CONFLICTS)
    conflicts = sum(row[2]["kind"] in CONFLICTS for row in rows)
    coverage = "linked"
    if not stats["linked_tables"]:
        coverage = "uncovered"
        print("::warning title=PropParity::No source-linked tables. Check path and table format.")
    elif any(s and (s["parse_errors"] or s["skipped_files"]) for s in (stats, base)):
        coverage = "partial"
        print("::warning title=PropParity::Partial scan. See the summary for skipped files.")
    if base and base["linked_tables"] > stats["linked_tables"]:
        print("::warning title=PropParity::Fewer tables linked than in the base. Check coverage.")
    counts = {
        "findings": len(rows),
        "conflicts": conflicts,
        "existing": len(existing),
        "dropped": len(dropped),
        "linked-tables": stats["linked_tables"],
        "matched-fields": stats["matched_fields"],
        "coverage": coverage,
    }
    _append("GITHUB_OUTPUT", "".join(f"{k}={v}\n" for k, v in counts.items()))
    _append("GITHUB_STEP_SUMMARY", _summary(counts, stats, base, rows, prefix, policy))
    for line in islice(annotations(rows, prefix), limit):
        print(line)
    print("PropParity " + " ".join(f"{k}={v}" for k, v in counts.items()))
    if coverage == "uncovered" and policy != "never":
        return 2
    if policy == "findings" and rows or policy == "conflicts" and conflicts:
        return 1
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        return run()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print("::error title=PropParity::" + escape(error))
        return 2
