"""GitHub Actions adapter. Inputs come from the composite step's environment."""

import os
import re
import subprocess
import sys
from heapq import nsmallest
from itertools import islice
from pathlib import Path, PureWindowsPath
from urllib.parse import quote

from propparity.cli import (
    CONFLICTS,
    annotations,
    coverage_warnings,
    describe,
    display_count,
    display_rows,
    escape,
    findings,
    locations,
)
from propparity.crosscheck import scan
from propparity.delta import partition, scope_changes, unlinked
from propparity.git_base import missing_checkout_inputs, scan_commit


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
    return root, workspace, policy, int(limit)


def _checkout(root, workspace):
    """Find the nearest checkout, including Git worktrees, inside this workspace."""
    directory = root
    while True:
        marker = directory / ".git"
        if marker.is_dir() or marker.is_file():
            return directory
        if directory == workspace:
            return None
        directory = directory.parent


def _code(text):
    text = " ".join(text.split()).replace("`", "'")
    return "`" + text[:360] + "`"


def _cell(text):
    # Only tables need pipe escaping. Lists should show the original path.
    return _code(text.replace("|", r"\|"))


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


def _coverage_details(report, baseline, prefix):
    """Keep paths out of workflow commands and sample only repository-relative names."""
    details = {}
    for revision, scan_data in (("Current", report), ("Base", baseline)):
        if scan_data is None:
            continue
        for key in ("parse_errors", "skipped_files"):
            entries = scan_data[key]
            if not entries:
                continue
            quantity = f"{len(entries)} file{'s' if len(entries) != 1 else ''}"
            if key == "parse_errors":
                title = f"{revision} scan found {quantity} with parse errors"
            else:
                title = f"{revision} scan skipped {quantity}"
            examples = []
            # File-system and Git walks may visit the same paths in different orders.
            paths = entries if key == "parse_errors" else (e["path"] for e in entries)
            for path in nsmallest(3, paths):
                # An os.walk error can carry an absolute path on the runner.
                parts = PureWindowsPath(path)
                if parts.anchor or ".." in parts.parts:
                    examples.append("(path unavailable)")
                else:
                    examples.append(_code((prefix / path).as_posix()))
            if len(entries) > 3:
                examples.append(f"{len(entries) - 3} more")
            details[title] = ", ".join(examples)
    return details


def _lost_pages(dropped, current, prefix):
    pairs = {tuple(sorted(p["paths"])) for p, _, _ in unlinked(dropped, current)}
    for paths in nsmallest(3, pairs):
        yield " and ".join(_code((prefix / path).as_posix()) for path in paths)


def _summary(counts, stats, base, rows, prefix, policy, details, warnings, lost, kind_changes=()):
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
        if warnings:
            lines.extend(["", *(f"- {message}" for message in warnings)])
        if lost:
            lines.extend(["", "**Affected base pages** (up to three pairs)", ""])
            lines.extend(f"- {pair}" for pair in lost)
        if kind_changes:
            lines.extend(
                [
                    "",
                    "**Review the same field** · The finding changed kind. Check both versions before counting a fix.",
                    "",
                ]
            )
            for before, after in kind_changes[:3]:
                path, line = locations(*before)[0]
                previous = _code(f"{(prefix / path).as_posix()}:{line}")
                current = _location(prefix, *locations(*after)[0])
                lines.append(
                    f"- {_code(after[2]['field'])} · {_code(before[2]['kind'])} → {_code(after[2]['kind'])} "
                    f"· base {previous} → current {current}"
                )
            if len(kind_changes) > 3:
                lines.append(
                    f"- {len(kind_changes) - 3} more. Use the CLI with `--verbose` for all changes."
                )
    if deferred := stats.get("deferred_hints", {}).get("deprecated-target"):
        lines.extend(
            [
                "",
                f"Name suggestions targeting @deprecated members in this scan were set aside "
                f"({deferred}). Review their source and document locations in the CLI JSON "
                "under `unverified`.",
            ]
        )
    if count := stats.get("deferred_hints", {}).get("distinct-api-roles"):
        lines.extend(
            [
                "",
                f"Spelling suggestions with separate callback or slot evidence ({count}) "
                "were set aside. See both source locations under `unverified` in the CLI JSON.",
            ]
        )
    if details:
        lines.extend(["", "**Coverage details**", ""])
        lines.extend(f"- {title} · {paths}" for title, paths in details.items())
    if not stats["linked_tables"]:
        lines.extend(["", "**No source-linked tables. Check the scan path and table format.**"])
    if rows:
        preview = list(display_rows(rows))
        if note := display_count(len(rows), len(preview)):
            lines.extend(["", note.strip()])
        lines.extend(["", "| Documentation | Finding | Source |", "| --- | --- | --- |"])
        for page, table, item in preview[:20]:
            positions = ", ".join(
                _location(prefix, path, line) for path, line in locations(page, table, item)
            )
            source = _location(prefix, *item["source"])
            lines.append(f"| {positions} | {_cell(describe(item))} | {source} |")
        if len(preview) > 20:
            lines.extend(["", f"{len(preview) - 20} more findings omitted from this preview."])
    lines.extend(["", "Only linked tables are checked. Review these suggestions in context.", ""])
    return "\n".join(lines)


def _append(variable, text):
    if filename := os.environ.get(variable):
        with open(filename, "a", encoding="utf-8", newline="\n") as out:
            out.write(text)


def run():
    root, workspace, policy, limit = _options()
    checkout = _checkout(root, workspace)
    prefix = root.relative_to(checkout or workspace)
    sha = os.environ.get("PP_BASE", "")
    if sha and checkout is None:
        raise ValueError("base-sha requires a Git checkout inside the workspace.")
    baseline = scan_commit(root, sha) if sha else None
    report = scan(root)
    stats = report["summary"]
    omitted = list(missing_checkout_inputs(root)) if checkout is not None else []
    if omitted:
        report["skipped_files"].extend(
            {"path": path, "reason": "skip-worktree"} for path in omitted
        )
        stats["skipped_files"] = len(report["skipped_files"])
    base = baseline["summary"] if baseline else None
    kind_changes = []
    if baseline:
        rows, existing, dropped = partition(report, baseline, kind_changes=kind_changes)
    else:
        rows, existing, dropped = list(findings(report)), [], []
    # Surface conflicts before advisory hints when annotations are capped.
    rows.sort(key=lambda row: row[2]["kind"] not in CONFLICTS)
    conflicts = sum(row[2]["kind"] in CONFLICTS for row in rows)
    details = _coverage_details(report, baseline, prefix)
    coverage = "linked"
    if not stats["linked_tables"]:
        coverage = "uncovered"
        print("::warning title=PropParity::No source-linked tables. Check path and table format.")
    elif details:
        coverage = "partial"
        print("::warning title=PropParity::Partial scan. " + ". ".join(details) + ".")
    warnings, lost = [], []
    if baseline:
        changes = scope_changes(report, baseline, rows, dropped)
        warnings = list(coverage_warnings(stats, base, changes))
        if changes["no_longer_linked"]:
            lost = list(_lost_pages(dropped, report, prefix))
        for message in warnings:
            print("::warning title=PropParity::" + message)
    if omitted:
        note = (
            f"Sparse checkout omitted {len(omitted)} eligible input(s). "
            "Check out all source and documentation under the scan path."
        )
        print("::warning title=PropParity::" + note)
        details["Sparse checkout"] = note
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
    _append(
        "GITHUB_STEP_SUMMARY",
        _summary(counts, stats, base, rows, prefix, policy, details, warnings, lost, kind_changes),
    )
    for line in islice(annotations(rows, prefix), limit):
        print(line)
    print("PropParity " + " ".join(f"{k}={v}" for k, v in counts.items()))
    if (coverage == "uncovered" or omitted) and policy != "never":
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
