"""When a hint changes kind, its two occurrences still count independently."""

import copy
import unittest

from propparity.delta import partition
from tests.test_delta import field, report, sections


def fixture():
    old = sections(("Props", 5))
    now = sections(("Props", 8))
    row = now["pages"][0]["tables"][0]
    row["findings"] = [
        dict(
            field="onSelect",
            kind="possible-omission",
            side=0,
            doc_line=12,
            source=["chip.ts", 18],
            check_side=1,
        )
    ]
    return now, old


def changes(now, old):
    pairs = []
    regular = partition(now, old)
    with_context = partition(now, old, kind_changes=pairs)
    if regular != with_context:
        raise AssertionError("Context must not affect counts or identity")
    return pairs


class ChangedKindTests(unittest.TestCase):
    def test_kind_change_between_two_stable_sections(self):
        now, old = fixture()
        self.assertEqual([len(x) for x in partition(now, old)], [1, 0, 1])
        [(before, after)] = changes(now, old)
        self.assertEqual(before[2]["kind"], "callback-order")
        self.assertEqual(after[2]["kind"], "possible-omission")
        self.assertEqual(changes(old, now), [(after, before)])

    def test_same_kind_different_value_is_not_a_kind_change(self):
        old = sections(("Props", 5))
        now = copy.deepcopy(old)
        now["pages"][0]["tables"][0]["findings"][0]["observed"].reverse()
        self.assertFalse(changes(now, old))

    def test_require_unique_source_document_and_section(self):
        for key, value in [("field", "onCancel"), ("source", ["other.ts", 14]), ("check_side", 0)]:
            with self.subTest(key=key):
                now, old = fixture()
                now["pages"][0]["tables"][0]["findings"][0][key] = value
                self.assertFalse(changes(now, old))
        for old in (
            sections(("Props", None), ("Options", 8)),
            report(field()),
            sections(("Props", 5), ("Props", None)),
        ):
            with self.subTest(old=old):
                self.assertFalse(changes(fixture()[0], old))

    def test_no_guessing_when_multiple_hints_exist_for_one_field(self):
        for index in (0, 1):
            reports = fixture()
            table = reports[index]["pages"][0]["tables"][0]
            table["findings"].append(field(kind="type-shape"))
            self.assertFalse(changes(*reports))

    def test_shared_typo_has_two_documents(self):
        now, old = fixture()
        old["pages"][0]["tables"][0]["findings"] = [
            field(kind="shared-spelling-hint", lines=[5, 7], observed="onSelectx")
        ]
        self.assertFalse(changes(now, old))

    def test_pair_order_and_lines_are_not_document_identity(self):
        now, old = fixture()
        page = now["pages"][0]
        page["paths"].reverse()
        item = page["tables"][0]["findings"][0]
        item.update(side=1, check_side=0)
        self.assertEqual(len(changes(now, old)), 1)
