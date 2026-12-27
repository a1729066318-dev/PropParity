import unittest

from propparity.delta import partition
from tests.test_delta import sections

LEFT = ("leftIcon", "leftText")
RIGHT = ("rightIcon", "rightText")


def tables(*entries):
    report = sections(*[("Props", line) for _, line in entries])
    for table, (keys, _) in zip(report["pages"][0]["tables"], entries):
        table["evidence"] = dict.fromkeys(("onSelect", *keys), ["chip.ts", 14])
    return report


class SectionTests(unittest.TestCase):
    def test_repair_and_regression_with_repeated_or_renamed_titles(self):
        base = tables((LEFT, 5), (RIGHT, None))
        now = tables((LEFT, None), (RIGHT, 13))
        self.assertEqual(list(map(len, partition(now, base))), [1, 0, 1])
        for report, suffix in ((base, ""), (now, " API")):
            for table, title in zip(report["pages"][0]["tables"], ("Left", "Right")):
                table["headings"] = [title, title + suffix]
        self.assertEqual(list(map(len, partition(now, base))), [1, 0, 1])

    def test_insert_before_existing_table(self):
        base = tables((RIGHT, 5))
        now = tables((LEFT, 5), (RIGHT, 13))
        new, existing, dropped = partition(now, base)
        self.assertEqual([r[2]["check_line"] for r in new], [5])
        self.assertEqual([r[2]["check_line"] for r in existing], [13])
        self.assertEqual(dropped, [])

    def test_edits_and_weak_evidence_do_not_reopen_old_findings(self):
        for base, now in (
            (tables((LEFT, 5)), tables(((*LEFT, "size"), 13))),
            (tables((LEFT, 5), (RIGHT, None)), tables((RIGHT, None), (LEFT, 13))),
            (tables((LEFT, 5), (LEFT, None)), tables((LEFT, None), (LEFT, 13))),
            (tables(("a", 5), ("b", None)), tables(("a", None), ("b", 13))),
        ):
            self.assertEqual(list(map(len, partition(now, base))), [0, 1, 0])

    def test_stable_titles_take_priority_over_fields(self):
        base = tables((LEFT, 5), (RIGHT, None))
        now = tables((RIGHT, 5), (LEFT, None))
        for report in (base, now):
            report["pages"][0]["tables"][0]["headings"] = ["Options", "Options"]
        self.assertEqual(list(map(len, partition(now, base))), [0, 1, 0])
