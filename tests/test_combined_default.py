"""Regression tests for strictly delimited combined type and default cells."""

import unittest
from itertools import product

from propparity.combined_default import split_combined_cell


class CombinedDefaultTests(unittest.TestCase):
    def assert_rejected(self, *cells):
        for cell in cells:
            with self.subTest(cell=cell):
                self.assertIsNone(split_combined_cell(cell))

    def test_preserves_type_spelling_and_literal_precision(self):
        examples = {
            "boolean": ("true", "false"),
            "number": ("0", "-0", "-2", "0.50", "-0.000", "12345678901234567890.12300"),
        }
        for kind, values in examples.items():
            for value, parens, type_tick, suffix_tick in product(
                values, ("()", "（）"), ("", "`"), ("", "`")
            ):
                original = f"{type_tick}{kind}{type_tick}"
                suffix = f"{suffix_tick}{parens[0]}{value}{parens[1]}{suffix_tick}"
                cell = f"{original} {suffix}"
                with self.subTest(cell=cell):
                    self.assertEqual(split_combined_cell(cell), (original, value))

    def test_horizontal_padding_and_separator(self):
        for gap in (" ", "\t", "\u00a0", "\u3000", " \t\u00a0\u3000 "):
            with self.subTest(gap=gap):
                cell = f"{gap}`number`{gap}`(0.50)`{gap}"
                self.assertEqual(split_combined_cell(cell), ("`number`", "0.50"))
        self.assert_rejected("boolean(true)", "boolean`(true)`", "`number`（5）", "number\u200b(1)")

    def test_rejects_line_breaks_even_at_edges(self):
        for sep in ("\n", "\r", "\r\n", "\v", "\f", "\x85", "\u2028", "\u2029"):
            self.assert_rejected(
                sep + "number (2)",
                "number (2)" + sep,
                "number " + sep + "(2)",
                "number (2" + sep + "0)",
                "boolean (true)" + sep + "boolean (false)",
            )

    def test_enforces_length_before_trimming(self):
        value = "1" * (512 - len("number ()"))
        cell = f"number ({value})"
        self.assertEqual(len(cell), 512)
        self.assertEqual(split_combined_cell(cell), ("number", value))
        self.assert_rejected(cell + " ", " " + cell, f"number (1{value})")

    def test_rejects_missing_values_and_non_strings(self):
        self.assert_rejected(
            None,
            True,
            4,
            0.5,
            b"number (1)",
            ["number (1)"],
            {},
            "",
            "  ",
            "boolean",
            "(true)",
            "number ()",
            "number （）",
            "number `()`",
        )

    def test_rejects_mismatches_and_non_scalars(self):
        self.assert_rejected(
            "boolean (0)",
            "`boolean` `(1)`",
            "number (true)",
            "`number` （false）",
            "boolean (TRUE)",
            "Boolean (true)",
            "Number (1)",
            "string (true)",
            "bool (true)",
            "any (0)",
            "number[] (1)",
            "number | null (1)",
            "(x: number) => number (1)",
            "`() => boolean` `(false)`",
        )

    def test_rejects_invalid_numbers_and_quoted_values(self):
        invalid = (
            "00",
            "-01",
            "00.5",
            "-00.50",
            "+1",
            "1.",
            ".5",
            "-.5",
            "1e3",
            "0xA",
            "1_000",
            "1,000",
            "１２",
            "١٢",
            "NaN",
            "Infinity",
            "-Infinity",
            "null",
            "undefined",
            "360px",
            "100%",
            "1 2",
            " 1",
            "1 ",
            "'1'",
            '"2"',
            "`0`",
        )
        self.assert_rejected(*(f"number ({value})" for value in invalid))
        self.assert_rejected("boolean `('false')`", 'boolean ("true")', "boolean (`false`)")

    def test_rejects_broken_or_extra_delimiters(self):
        self.assert_rejected(
            "`number (1)",
            "number` (1)",
            "``number`` (1)",
            "`number (1)`",
            "number `(1)",
            "number (1)`",
            "number ``(1)``",
            "number `(1`)",
            "number (1）",
            "number （1)",
            "number ((1))",
            "number （(1)）",
            "number (1",
            "number 1)",
            "number (1))",
            "number (1) (2)",
            "boolean `(true)` `(false)`",
            "boolean (true, false)",
            "number (1) extra",
        )


if __name__ == "__main__":
    unittest.main()
