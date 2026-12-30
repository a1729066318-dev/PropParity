import unittest
from pathlib import PurePosixPath

from propparity.action import _summary
from propparity.crosscheck import analyze, parse

REACT = """import type { Props as External } from "external"
export interface PanelProps extends Omit<External, "internal"> {
  size: number
  width: number
  rootClassName?: string
}
interface InternalPanelProps extends PanelProps { _tick: number }
const InternalPanel = (props: InternalPanelProps) => {
  const { rootClassName, rowClassName, size } = props
  const row = (i: number) => rowClassName(i)
  return combine(rootClassName, row(size))
}
"""
VUE = """import { defineComponent } from "vue"
import { initDefaultProps } from "./defaults"
export const panelProps = () => {
  return { size: Number, width: Number, expandColumnWidth: Number }
}
const Panel = defineComponent({
  props: initDefaultProps(panelProps(), {}),
  slots: Object as CustomSlotsType<{
    expandColumnTitle?: any
  }>,
})
"""
CALLBACK = "function(record, index): string"
SLOT = "v-slot"


def doc(name, cell, extra=""):
    return (
        "## Props\n| Name | Type |\n| --- | --- |\n"
        f"| size | number |\n| width | number |\n| {name} | {cell} |\n{extra}"
    )


class DistinctRoles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {
            "react": REACT,
            "vue": VUE,
            "omitted": REACT.replace('"internal"', '"rowClassName"'),
            "child-field": REACT.replace("_tick: number", "publicValue: number"),
            "child-declared": REACT.replace("_tick: number", "rowClassName: Function"),
            "shadow": REACT.replace("(i: number)", "(rowClassName: any, i: number)"),
            "alias": REACT.replace(", rowClassName,", ", other: rowClassName,"),
            "other-object": REACT.replace("= props\n", "= options\n"),
            "not-called": REACT.replace("rowClassName(i)", "record.rowClassName(i)"),
            "unused-target": REACT.replace("combine(rootClassName,", "combine("),
            "wrong-target": REACT.replace("rootClassName?: string", "rootClassName?: number"),
            "other-component": REACT.replace("const InternalPanel", "const Helper"),
            "other-factory": VUE.replace(
                "initDefaultProps(panelProps()", "initDefaultProps(other()"
            ),
            "other-slot": VUE.replace("expandColumnTitle?", "expandColumnTitl?"),
            "comment": VUE.replace("expandColumnTitle?", "// expandColumnTitle?"),
            "spread": VUE.replace("  props:", "  ...other,\n  props:"),
            "slot-type": VUE.replace("CustomSlotsType", "OtherConfig"),
            "factory-unknown": VUE.replace("return { size:", "return { ...other, size:"),
            "deprecated": REACT.replace(
                "  rootClassName?", "  /** @deprecated */\n  rootClassName?"
            ),
            "renamed": REACT.replace("rowClassName", "paneStyleName").replace(
                "rootClassName", "panelStyleName"
            ),
            "g6": (
                "interface PanelProps extends Unknown {size:number;width:number;controlPoint:Point}"
                "interface OtherProps {controlPoints:Point[]}"
            ),
            "footer": (
                "interface PanelProps extends Unknown {label:string;links:string;content:string;"
                "chips:string;onChipClick:Function;onLinkClick:Function}"
            ),
            "contract": REACT.replace("width: number", "width: number[]\n  limit: number"),
        }
        files = [(f"{k}/panel/Panel.tsx", v) for k, v in cls.cases.items()]
        cls.asts = dict(zip(cls.cases, parse(files)))

    def report(self, case, left=None, right=None):
        path = f"{case}/panel/"
        if left is None:
            left = (
                doc("expandColumnTitle", SLOT)
                if "defineComponent" in self.cases[case]
                else doc("rowClassName", CALLBACK)
            )
        data = analyze(
            {path + "en.md": left, path + "zh.md": left if right is None else right},
            [self.asts[case]],
        )
        self.assertEqual(data["summary"]["parse_errors"], 0)
        self.assertEqual(data["summary"]["linked_tables"], 1)
        return data

    def test_two_locations_and_original_hint_are_retained(self):
        for case, role, name, target, src in (
            ("react", "callback", "rowClassName", "rootClassName", 5),
            ("vue", "slot", "expandColumnTitle", "expandColumnWidth", 4),
        ):
            with self.subTest(case=case):
                result = self.report(case)
                stats = result["summary"]
                self.assertEqual(stats["deferred_hints"], {"distinct-api-roles": 1})
                self.assertEqual(stats["finding_types"], {})
                (note,) = result["pages"][0]["tables"][0]["unverified"]
                self.assertEqual(note["kind"], "shared-spelling-hint")
                self.assertEqual((note["observed"], note["field"]), (name, target))
                self.assertEqual(note["role"], role)
                self.assertEqual(note["lines"], [6, 6])
                self.assertEqual(note["source"], [case + "/panel/Panel.tsx", src])
                self.assertEqual(note["role_source"], [case + "/panel/Panel.tsx", 9])
                self.assertNotIn(name, result["pages"][0]["tables"][0]["evidence"])
                summary = _summary(
                    {"conflicts": 0, "coverage": "linked"},
                    stats,
                    None,
                    [],
                    PurePosixPath(),
                    "findings",
                    {},
                    [],
                    [],
                )
                self.assertIn("separate callback or slot evidence (1)", summary)

    def test_ambiguous_or_unrelated_uses_keep_the_hint(self):
        for case in (
            "omitted",
            "child-field",
            "shadow",
            "alias",
            "other-object",
            "not-called",
            "unused-target",
            "wrong-target",
            "other-component",
            "other-factory",
            "other-slot",
            "comment",
            "spread",
            "slot-type",
            "factory-unknown",
        ):
            with self.subTest(case=case):
                stats = self.report(case)["summary"]
                self.assertEqual(stats["finding_types"], {"shared-spelling-hint": 1})
                self.assertFalse(stats["deferred_hints"])

    def test_explicit_public_child_does_not_resolve_ambiguous_source(self):
        path = "child-declared/panel/"
        docs = {path + lang + ".md": doc("rowClassName", CALLBACK) for lang in ("en", "zh")}
        data = analyze(docs, [self.asts["child-declared"]])
        self.assertEqual(data["summary"]["ambiguous_tables"], 1)
        self.assertFalse(data["summary"]["deferred_hints"])

    def test_require_both_exact_doc_types_and_unique_names(self):
        for case, name, cell in (
            ("vue", "expandColumnTitle", SLOT),
            ("react", "rowClassName", CALLBACK),
        ):
            for right in (doc(name, "unknown"), doc(name, cell, f"| {name} | {cell} |\n")):
                with self.subTest(case=case, right=right):
                    stats = self.report(case, doc(name, cell), right)["summary"]
                    self.assertEqual(stats["finding_types"], {"shared-spelling-hint": 1})

    def test_generic_names_and_deprecation_precedence(self):
        data = self.report("renamed", doc("paneStyleName", CALLBACK))
        self.assertEqual(data["summary"]["deferred_hints"], {"distinct-api-roles": 1})
        data = self.report("deprecated")
        self.assertEqual(data["summary"]["deferred_hints"], {"deprecated-target": 1})

    def test_partial_single_point_and_unrelated_plural_remain_actionable(self):
        data = self.report("g6", doc("controlPoints", "Point"))
        self.assertEqual(data["summary"]["finding_types"], {"shared-spelling-hint": 1})
        (finding,) = data["pages"][0]["tables"][0]["findings"]
        self.assertEqual(finding["field"], "controlPoint")

    def test_repeated_and_different_names_are_retained(self):
        def footer(fields):
            return "## Props\n| Name | Type |\n| --- | --- |\n" + "".join(
                f"| {field} | string |\n" for field in fields.split()
            )

        data = self.report(
            "footer",
            footer("label links label chips onTagClick onLinkClick"),
            footer("label links content chips onChipClick onLinkClick"),
        )
        self.assertEqual(
            data["summary"]["finding_types"], {"repeated-name": 1, "different-name": 1}
        )

    def test_same_table_omission_and_type_mismatches_still_fire(self):
        page = doc("rowClassName", CALLBACK)
        data = self.report("contract", page + "| limit | number |\n", page)
        self.assertEqual(data["summary"]["deferred_hints"], {"distinct-api-roles": 1})
        self.assertEqual(
            data["summary"]["finding_types"], {"possible-omission": 1, "type-shape": 2}
        )
        self.assertEqual(data["summary"]["matched_fields"], 3)
