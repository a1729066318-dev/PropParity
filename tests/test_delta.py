"""Regression checks for per-occurrence matching, independent of Git."""

import copy
import unittest

from propparity.delta import partition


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


class DeltaTests(unittest.TestCase):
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
