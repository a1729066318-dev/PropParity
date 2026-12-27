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


def annotations(rows, prefix):
    for page, table, item in rows:
        level = "warning" if item["kind"] in CONFLICTS else "notice"
        for path, line in locations(page, table, item):
            target = escape((prefix / path).as_posix(), prop=True)
            yield (
                f"::{level} file={target},line={int(line)},title=PropParity::{escape(explain(item, prefix))}"
            )


def show_github(report, root):
    """Print file annotations with paths relative to the checkout."""
    try:
        prefix = root.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        prefix = Path()
    for annotation in annotations(findings(report), prefix):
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
        f"{sum(s['finding_types'].values())} review hints."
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
        print("Deferred for section review:", s["deferred_hints"])
    if verbose:
        for page in report["pages"]:
            print("\n" + " <> ".join(page["paths"]) + " [" + page["status"] + "]")
            for table in page["tables"]:
                decl = table["declaration"]
                name = f"{decl['file']}:{decl['line']} {decl['name']}" if decl else table["status"]
                print(" ", table["doc_lines"], name)
        for path in report["parse_errors"]:
            print("  Parse error:", path)
    for page, table, item in findings(report):
        positions = ", ".join(f"{file}:{line}" for file, line in locations(page, table, item))
        print(f"{positions}  {explain(item)}")
    if not s["linked_tables"]:
        print("No source-linked tables. Check your input directory and document format.")
    else:
        print(
            f"{sum(s['finding_types'].values())} review hints. Unmatched sections remain unchecked."
        )


def show_comparison(report, github=False):
    comparison = report["comparison"]
    base = comparison["base_summary"]
    if comparison["head_sha"] is not None:
        print("Scanned commit:", comparison["head_sha"])
    print(
        f"Compared with {comparison['base_sha']}: {comparison['new']} new, "
        f"{comparison['existing']} existing, {comparison['dropped']} no longer reported."
    )
    warning = "::warning title=PropParity::" if github else "Warning: "
    if not base["linked_tables"]:
        print(warning + "No source-linked tables in the base. All current hints count as new.")
    if base["parse_errors"] or base["skipped_files"]:
        print(
            warning + f"Partial base scan. Parse failures {base['parse_errors']}, "
            f"skipped files {base['skipped_files']}."
        )
    if base["linked_tables"] > report["summary"]["linked_tables"]:
        print(warning + "Fewer tables linked than in the base. Check coverage.")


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
        "--verbose", action="store_true", help="show linked declarations and unresolved tables"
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
    if args.head_sha is not None and args.base_sha is None:
        cli.error("--head-sha requires --base-sha")
    try:
        base = scan_commit(args.root, args.base_sha) if args.base_sha is not None else None
        if args.head_sha is None:
            result = scan(args.root)
        else:
            result = scan_commit(args.root, args.head_sha, side="head")
        if base is not None:
            result = new_findings(result, base, args.base_sha, args.head_sha)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        cli.error(escape(exc) if args.github else str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.github:
        show_github(result, args.root)
    else:
        show(result, args.verbose)
    if not args.json and "comparison" in result:
        show_comparison(result, args.github)
    s = result["summary"]
    if not s["linked_tables"]:
        return 2
    if args.fail_on_findings and s["pairs_with_findings"]:
        return 1
    if args.fail_on_conflicts and CONFLICTS.intersection(s["finding_types"]):
        return 1
    return 0
