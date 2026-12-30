"""Regression checks for per-occurrence matching, independent of Git."""

import copy
import unittest

from propparity.delta import partition, scope_changes


def report(*items):
    return {
        "pages": [
            {
                "paths": ["chip/en.md", "chip/ja.md"],
                "tables": [
                    {
                        "doc_lines": [2, 2],
                        "declaration": {"file": "chip.ts", "line": 1, "name": "ChipProps"},
                        "findings": list(items),
                    },
                    {"declaration": None, "findings": []},
                ],
            }
        ]
    }


def field(**changes):
    result = {
        "field": "onSelect",
        "kind": "callback-order",
        "check_side": 1,
        "check_line": 5,
        "observed": ["event", "item"],
        "expected": ["item", "event"],
        "source": ["chip.ts", 14],
    }
    result.update(changes)
    return result


def sections(*entries):
    result = report()
    page = result["pages"][0]
    template = page["tables"][0]
    page["tables"] = [
        dict(template, headings=[title, title], findings=[field(check_line=line)] if line else [])
        for title, line in entries
    ]
    return result


class DeltaTests(unittest.TestCase):
    def test_missing_scope_counts_occurrences_and_includes_clean_links(self):
        old = report(field(), field())
        now = report()
        page = now["pages"][0]
        page["paths"].reverse()
        table = page["tables"][0]
        table["declaration"]["line"] += 1
        self.assertEqual(scope_changes(now, old, [], partition(now, old)[2])["no_longer_linked"], 0)
        table["declaration"]["file"] = "other.ts"
        gone = partition(now, old)[2]
        self.assertEqual(scope_changes(now, old, [], iter(gone))["no_longer_linked"], 2)
        self.assertEqual(scope_changes(old, now, iter(gone), [])["newly_linked"], 2)

    def test_repair_cannot_hide_a_regression_in_another_section(self):
        base = sections(("Props", 5), ("Options", None))
        now = sections(("Props", None), ("Options", 17))
        new, old, gone = partition(now, base)
        self.assertEqual([row[2]["check_line"] for row in new], [17])
        self.assertEqual(old, [])
        self.assertEqual([row[2]["check_line"] for row in gone], [5])

    def test_annotate_the_new_section_even_when_it_comes_first(self):
        base = sections(("Options", 17))
        now = sections(("Props", 5), ("Options", 21))
        new, old, gone = partition(now, base)
        self.assertEqual([row[2]["check_line"] for row in new], [5])
        self.assertEqual([row[2]["check_line"] for row in old], [21])
        self.assertEqual(gone, [])
        self.assertEqual([row[2]["check_line"] for row in partition(base, now)[2]], [5])

    def test_reordered_renamed_and_repeated_headings(self):
        for before, after in (
            ([("Props", 5), ("Options", None)], [("Options", None), ("Props", 30)]),
            ([("Props", 5), ("Options", None)], [("API", 6), ("Options", None)]),
            ([("Props", 5), ("Props", None)], [("Props", None), ("Props", 9)]),
            ([("Props", 5), ("Props", None)], [("API", 5), ("Props", None)]),
        ):
            with self.subTest(before=before, after=after):
                result = partition(sections(*after), sections(*before))
                self.assertEqual(list(map(len, result)), [0, 1, 0])

    def test_shifts_and_reordered_pages(self):
        current = report(field(check_line=101, check_side=0, source=["chip.ts", 78]))
        current["pages"][0]["paths"].reverse()
        original = copy.deepcopy(current)
        new, old, gone = partition(current, report(field()))
        self.assertEqual((new, len(old), gone), ([], 1, []))
        self.assertIs(old[0][0], current["pages"][0])
        self.assertEqual(current, original)

    def test_changes_in_evidence_or_side_are_new(self):
        for change in (
            {"check_side": 0},
            {"observed": ["click", "item"]},
            {"expected": ["item", "click"]},
            {"source": ["other.ts", 14]},
            {"kind": "type-shape"},
            {"field": "onPress"},
        ):
            with self.subTest(change=change):
                new, old, gone = partition(report(field(**change)), report(field()))
                self.assertEqual((len(new), old, len(gone)), (1, [], 1))

    def test_different_declarations(self):
        other = report(field())
        other["pages"][0]["tables"][0]["declaration"]["name"] = "OtherProps"
        self.assertEqual(list(map(len, partition(report(field()), other))), [1, 0, 1])

    def test_types_and_missing_values_are_distinct(self):
        for before, after in [(True, 1), (1, "1"), (False, 0), (None, "null")]:
            self.assertEqual(
                len(partition(report(field(expected=after)), report(field(expected=before)))[0]), 1
            )
        item = field()
        del item["expected"]
        self.assertEqual(len(partition(report(item), report(field(expected=None)))[0]), 1)

    def test_duplicates_keep_their_order(self):
        now = report(field(check_line=10), field(check_line=17), field(field="color"))
        base = report(field(), field(field="mode"), field(field="size"))
        new, old, gone = partition(now, base)
        self.assertEqual([v[2]["field"] for v in new], ["onSelect", "color"])
        self.assertEqual([v[2]["check_line"] for v in old], [10])
        self.assertEqual([v[2]["field"] for v in gone], ["mode", "size"])
        self.assertEqual([v[2]["check_line"] for v in partition(base, now)[2]], [17, 5])

    def test_missing_row_and_shared_spellings(self):
        omission = {
            "field": "active",
            "kind": "possible-omission",
            "source": ["chip.ts", 8],
            "check_side": 0,
        }
        shared = {
            "field": "active",
            "kind": "shared-spelling-hint",
            "source": ["chip.ts", 8],
            "lines": [22, 15],
            "observed": "actve",
        }
        base = report(omission, shared)
        now = report(dict(shared, lines=[42, 35]), omission)
        self.assertEqual(list(map(len, partition(now, base))), [0, 2, 0])
        self.assertEqual(list(map(len, partition(report(), base))), [0, 0, 2])
