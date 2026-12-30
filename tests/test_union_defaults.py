"""Read numeric defaults for exactly string | number when docs agree on the union."""

import unittest

from tests.test_contracts import compare, doc
from tests.test_setup_defaults import sfc


def component(shape="string | number", value="14"):
    return sfc(
        "export type ChipProps = Partial<{ size: " + shape + " }>\n"
        "const props = withDefaults(defineProps<ChipProps>(), { size: " + value + " })"
    )


def inspect(text, left, right=None):
    return compare([("chip/Chip.vue", text)], doc(("size", *left)), doc(("size", *(right or left))))


class NumberOrString(unittest.TestCase):
    def test_requires_explicit_union_and_numeric_literal_on_both_sides(self):
        result, items = inspect(
            component(),
            (r"string \| number", "`16`"),
            (r"number \| string", "14.00"),
        )
        self.assertEqual(result["summary"]["default_checks"], 2)
        self.assertEqual(result["summary"]["type_checks"], 0)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["kind"], "default-value")
        self.assertEqual(items[0]["observed"], "16")
        self.assertEqual(items[0]["expected"], "14")
        self.assertEqual(items[0]["source"], ["chip/Chip.vue", 3])

    def test_switch_member_order_and_one_unclear_translation(self):
        report, items = inspect(
            component("number | string", "-0.30"),
            (r"`number \| string`", "0.3"),
            ("number", "1"),
        )
        self.assertEqual(report["summary"]["default_checks"], 1)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["check_side"], 0)
        self.assertEqual(items[0]["expected"], "-0.3")

    def test_observed_value_or_type_is_not_unambiguous(self):
        t = r"string \| number"
        for left in [
            (t, "false"),
            (t, "true"),
            (t, "`'16'`"),
            (t, "12px"),
            ("number", "15"),
            ("string", "15"),
            (r"number \| string \| undefined", "15"),
            (r"boolean \| number", "15"),
            (r"string \| number[]", "15"),
        ]:
            with self.subTest(left=left):
                report, items = inspect(component(), left)
                self.assertEqual(report["summary"]["default_checks"], 0)
                self.assertFalse(items)

    def test_exclude_other_unions_expressions_and_strings(self):
        for shape, value in [
            ("boolean | number", "1"),
            ("number | null", "1"),
            ("string | number | undefined", "3"),
            ("number | number", "4"),
            ("string | number", "true"),
            ("string | number", "'14'"),
            ("string | number", "compute()"),
            ("string | number", "2 + 3"),
        ]:
            with self.subTest(shape=shape, value=value):
                report, items = inspect(component(shape, value), (r"string \| number", "16"))
                self.assertEqual(report["summary"]["default_checks"], 0)
                self.assertFalse(items)
