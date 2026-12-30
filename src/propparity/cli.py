"""Command-line reporting and exit policy."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from propparity import __version__
from propparity.crosscheck import scan
from propparity.delta import findings, locations, new_findings
from propparity.git_base import scan_commit

CONFLICTS = frozenset({"different-name", "repeated-name", "callback-order"})


def describe(item):
    kind = item["kind"]
    field = item["field"]
    if kind == "callback-order":
        detail = f"{field}: ({', '.join(item['observed'])}) vs ({', '.join(item['expected'])})"
    elif kind in {"default-value", "type-shape"}:
        detail = f"{field} documents {item['observed']}, source declares {item['expected']}"
    elif kind == "possible-omission":
        detail = f"Check whether this table should also document {field}"
    elif kind == "shared-spelling-hint":
        detail = f"Both tables use {item['observed']}. Check against {field}"
    else:
        detail = f"Check {item['observed']} against {field} in the other table"
    return f"{kind}: {detail}"


def explain(item, prefix=Path()):
    file, line = item["source"]
    return f"{describe(item)} (source {(prefix / file).as_posix()}:{line})"


def escape(value, prop=False):
    value = str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        value = value.replace(":", "%3A").replace(",", "%2C")
    return value


def display_rows(rows):
    """Collapse repeated source checks of a shared anchor only when all evidence agrees."""
    seen = set()
    for row in rows:
        item = row[2]
        if item["kind"] in {"default-value", "type-shape", "callback-order"}:
            key = (
                tuple(locations(*row)),
                tuple(item["source"]),
                item["kind"],
                item["field"],
                json.dumps((item["observed"], item["expected"])),
            )
            if key in seen:
                continue
            seen.add(key)
        yield row


def display_count(total, distinct):
    if distinct == total:
        return ""
    return f" {distinct} distinct rows after grouping repeated source checks across locales."


def annotations(rows, prefix):
    yield from _annotations(display_rows(rows), prefix)


def _annotations(rows, prefix):
    for page, table, item in rows:
        level = "warning" if item["kind"] in CONFLICTS else "notice"
        for path, line in locations(page, table, item):
            target = escape((prefix / path).as_posix(), prop=True)
            yield (
                f"::{level} file={target},line={int(line)},title=PropParity::{escape(explain(item, prefix))}"
            )


def _hint_count(summary):
    count = sum(summary["finding_types"].values())
    return "1 review hint." if count == 1 else f"{count} review hints."


def show_github(report, root):
    """Print file annotations with paths relative to the checkout."""
    try:
        prefix = root.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        prefix = Path()
    rows = list(display_rows(findings(report)))
    for annotation in _annotations(rows, prefix):
        print(annotation)
    s = report["summary"]
    if not s["linked_tables"]:
        print(
            "::warning title=PropParity::No source-linked tables. Check paths and supported formats."
        )
    if s["parse_errors"] or s["skipped_files"]:
        print(
            f"::warning title=PropParity::Partial scan. Parse failures {s['parse_errors']}, skipped files {s['skipped_files']}."
        )
    print(
        f"PropParity: {s['linked_pairs']} of {s['pairs']} document pairs linked. "
        f"{s['linked_tables']} of {s['paired_tables']} table pairs linked. "
        f"{_hint_count(s)}" + display_count(sum(s["finding_types"].values()), len(rows))
    )


def show(report, verbose=False):
    s = report["summary"]
    print(
        f"Document pairs: {s['pairs']} | comparable: {s['comparable_pairs']} | linked: {s['linked_pairs']}"
    )
    print(
        f"Table pairs: {s['paired_tables']} | linked: {s['linked_tables']} | "
        f"ambiguous: {s['ambiguous_tables']} | unresolved: {s['unresolved_tables']}"
    )
    print(
        f"Fields linked: {s['matched_fields']} | parse errors: {s['parse_errors']} | skipped files: {s['skipped_files']}"
    )
    if s.get("default_checks") or s.get("type_checks"):
        print(
            f"Cells compared with source: {s['default_checks']} defaults, {s['type_checks']} types"
        )
    if s["deferred_hints"]:
        print("Deferred for manual review:", s["deferred_hints"])
    if verbose:
        for page in report["pages"]:
            print("\n" + " <> ".join(page["paths"]) + " [" + page["status"] + "]")
            for table in page["tables"]:
                decl = table["declaration"]
                name = f"{decl['file']}:{decl['line']} {decl['name']}" if decl else table["status"]
                print(" ", table["doc_lines"], name)
        for path in report["parse_errors"]:
            print("  Parse error:", path)
    rows = list(display_rows(findings(report)))
    for page, table, item in rows:
        positions = ", ".join(f"{file}:{line}" for file, line in locations(page, table, item))
        print(f"{positions}  {explain(item)}")
    if not s["linked_tables"]:
        print("No source-linked tables. Check your input directory and document format.")
    else:
        print(
            f"{_hint_count(s)} Unmatched sections remain unchecked."
            + display_count(sum(s["finding_types"].values()), len(rows))
        )


def coverage_warnings(stats, base, changes):
    """Explain when comparison counts can reflect a change in what we could check."""
    if not base["linked_tables"] and stats["linked_tables"]:
        yield "No source-linked tables in the base. All current hints count as new."
    elif count := changes["newly_linked"]:
        items = "finding" if count == 1 else "findings"
        yield (
            f"The base has no matching page pair and declaration for {count} new {items}. "
            "These hints may predate the change."
        )
    if count := changes["no_longer_linked"]:
        items = "finding" if count == 1 else "findings"
        yield (
            f"The current scan has no matching page pair and declaration for {count} dropped "
            f"{items}. Check for lost coverage before counting fixes."
        )
    if base["linked_tables"] > stats["linked_tables"]:
        yield "Fewer tables linked than in the base. Check coverage."


def show_comparison(report, github=False, kind_changes=()):
    comparison = report["comparison"]
    base = comparison["base_summary"]
    if comparison["head_sha"] is not None:
        print("Scanned commit:", comparison["head_sha"])
    print(
        f"Compared with {comparison['base_sha']}: {comparison['new']} new, "
        f"{comparison['existing']} existing, {comparison['dropped']} no longer reported."
    )
    for before, after in kind_changes:
        path, old_line = locations(*before)[0]
        _, line = locations(*after)[0]
        print(
            f"Review the same field {after[2]['field']}  "
            f"{before[2]['kind']} -> {after[2]['kind']}  "
            f"base {path}:{old_line} -> current {path}:{line}"
        )
    warning = "::warning title=PropParity::" if github else "Warning: "
    for message in coverage_warnings(report["summary"], base, comparison):
        print(warning + message)
    if base["parse_errors"] or base["skipped_files"]:
        print(
            warning + f"Partial base scan. Parse failures {base['parse_errors']}, "
            f"skipped files {base['skipped_files']}."
        )


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    cli = argparse.ArgumentParser(
        prog="propparity",
        description="Check localized Markdown API tables against JS, TS and Vue declarations.",
    )
    cli.add_argument("--version", action="version", version="%(prog)s " + __version__)
    cli.add_argument(
        "root",
        type=Path,
        help="path to a local repository containing documentation and source files",
    )
    cli.add_argument(
        "--base-sha",
        metavar="SHA",
        help="only report hints new since a local 40-character Git commit (includes local edits)",
    )
    cli.add_argument(
        "--head-sha",
        metavar="SHA",
        help="read a second local 40-character commit instead of working files (requires --base-sha)",
    )
    fmt = cli.add_mutually_exclusive_group()
    fmt.add_argument(
        "--json", action="store_true", help="write the full structured report to stdout"
    )
    fmt.add_argument(
        "--github", action="store_true", help="emit GitHub Actions annotations from a checkout root"
    )
    fmt.add_argument(
        "--verbose",
        action="store_true",
        help="show linked declarations, unresolved tables and changes in finding kind",
    )
    fail = cli.add_mutually_exclusive_group()
    fail.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="exit 1 for any review hint, including possible omissions",
    )
    fail.add_argument(
        "--fail-on-conflicts",
        action="store_true",
        help="exit 1 for different names, repeated names or callback order only",
    )
    args = cli.parse_args(argv)
    kind_changes = []
    if args.head_sha is not None and args.base_sha is None:
        cli.error("--head-sha requires --base-sha")
    try:
        base = scan_commit(args.root, args.base_sha) if args.base_sha is not None else None
        if args.head_sha is None:
            result = scan(args.root)
        else:
            result = scan_commit(args.root, args.head_sha, side="head")
        if base is not None:
            result = new_findings(
                result,
                base,
                args.base_sha,
                args.head_sha,
                kind_changes=kind_changes if args.verbose else None,
            )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        cli.error(escape(exc) if args.github else str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.github:
        show_github(result, args.root)
    else:
        show(result, args.verbose)
    if not args.json and "comparison" in result:
        show_comparison(result, args.github, kind_changes)
    s = result["summary"]
    if not s["linked_tables"]:
        return 2
    if args.fail_on_findings and s["pairs_with_findings"]:
        return 1
    if args.fail_on_conflicts and CONFLICTS.intersection(s["finding_types"]):
        return 1
    return 0
