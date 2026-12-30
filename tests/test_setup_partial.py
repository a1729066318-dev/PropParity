"""Exercise only literal defaults bound to a local Partial of a property list."""

import unittest

from propparity.crosscheck import parse
from tests.test_contracts import compare, doc
from tests.test_setup_defaults import sfc

SHAPE = "export type ChipProps = Partial<{ n: number }>"
CALL = "const props = withDefaults(defineProps<ChipProps>(), { n: 15 })"


class SetupPartialDefaults(unittest.TestCase):
    def test_exported_properties_and_literal_positions(self):
        text = sfc(
            """export type ChipProps = Partial<{
  n: number
  enabled: boolean
  width: string | number
  options: boolean[]
}>
const props = withDefaults(defineProps<ChipProps>(), {
  n: -0.25,
  enabled: false,
  width: 200,
  options: () => []
})"""
        )
        left = doc(("n", "number", "1"), ("enabled", "boolean", "false"), ("width", "number", "2"))
        right = doc(("n", "number", "-0.25"), ("enabled", "boolean", "true"))
        result, hints = compare([("chip/Chip.vue", text)], left, right)
        self.assertEqual(result["summary"]["default_checks"], 4)
        self.assertEqual(
            sorted(
                (h["field"], h["check_side"], h["expected"], h["source"])
                for h in hints
                if h["kind"] == "default-value"
            ),
            [
                ("enabled", 1, "false", ["chip/Chip.vue", 10]),
                ("n", 0, "-0.25", ["chip/Chip.vue", 9]),
            ],
        )

    def test_optional_export_only(self):
        fixtures = [
            sfc(prefix + "type ChipProps = Partial<{ n?: number }>\n" + CALL)
            for prefix in ("", "export ")
        ]
        files = [(f"local{i}/Chip.vue", text) for i, text in enumerate(fixtures)]
        for ast in parse(files):
            self.assertEqual(ast.get("setupDefaults"), [["ChipProps", 2, "n", 3, "15"]])

    def test_skip_uncertain_partial_bindings(self):
        shapes = (
            "export declare type ChipProps = Partial<{ n: number }>",
            "declare type ChipProps = Partial<{ n: number }>",
            "export type ChipProps<T> = Partial<{ n: number }>",
            "export type ChipProps = { n: number }",
            "export type ChipProps = Partial<Named>",
            "export type ChipProps = Other.Partial<{ n: number }>",
            "export type ChipProps = Partial<{ n: number }, Other>",
            "export type ChipProps = Partial<Readonly<{ n: number }>>",
            "export type ChipProps = Partial<{ n: number }> & Other",
            "export type ChipProps = Partial<{ n: number | string }>",
            "export type ChipProps = Partial<{ n: number; 'n': number }>",
            "export type ChipProps = Partial<{ n: number; [key]: number }>",
            "export type ChipProps = Partial<{ n: number; 'max-size': number; maxSize: number }>",
            "export type ChipProps = Partial<{ n: boolean }>",
            "import type { ChipProps } from './types'",
        )
        cases = [shape + "\n" + CALL for shape in shapes]
        for prefix in (
            "type Partial<T> = T",
            "import type { Partial } from './types'",
            "import type { Other as Partial } from './types'",
            "import type * as Partial from './types'",
            "interface Partial<T> { n: number }",
            "const Partial = other",
            "type ChipProps = { n: number }",
            "const model = defineModel<number>('n', { default: 1 })",
            "const defineProps = other",
            "import { withDefaults } from './helpers'",
        ):
            cases.append("\n".join([prefix, SHAPE, CALL]))
        for cfg in (
            "{ n: 15, ...rest }",
            "{ n: 15, 'n': 20 }",
            "{ [key]: 15 }",
            "{ n: compute() }",
            "{ n: 15, extra: 20 }",
        ):
            cases.append(SHAPE + "\n" + CALL.replace("{ n: 15 }", cfg))
        files = [(f"bad{i}/Chip.vue", sfc(text)) for i, text in enumerate(cases)]
        for ast, (_, text) in zip(parse(files), files):
            with self.subTest(source=text):
                self.assertFalse(ast.get("errors"))
                self.assertFalse(ast.get("setupDefaults"))
