import unittest

from propparity.crosscheck import analyze, parse
from tests.test_crosscheck import table


def report(files, left, right=None):
    docs = {
        "src/panel/en.md": table(left),
        "src/panel/zh.md": table(left if right is None else right),
    }
    return analyze(docs, parse([("src/panel/" + path, code) for path, code in files.items()]))


class DeprecatedTargets(unittest.TestCase):
    observed = ["size", "width", "indicator"]
    source = """interface PanelProps {
    size: number
    width: number
    /** @deprecated Use indicator instead. */
    indicatorSize: number
}"""

    def check_deferred(self, data, expected_path, expected_line):
        self.assertEqual(data["summary"]["parse_errors"], 0)
        self.assertEqual(data["summary"]["deferred_hints"], {"deprecated-target": 1})
        row = data["pages"][0]["tables"][0]
        self.assertEqual(row["findings"], [])
        (note,) = row["unverified"]
        self.assertEqual(note["kind"], "shared-spelling-hint")
        self.assertEqual(note["observed"], "indicator")
        self.assertEqual(note["field"], "indicatorSize")
        self.assertEqual(note["source"], ["src/panel/" + expected_path, expected_line])
        self.assertEqual(note["lines"], [6, 6])

    def test_only_deprecated_target_is_deferred(self):
        self.check_deferred(report({"panel.ts": self.source}, self.observed), "panel.ts", 5)

    def test_imported_base_keeps_its_original_position(self):
        data = report(
            {
                "shared.ts": "export " + self.source.replace("PanelProps", "Shared"),
                "index.ts": (
                    "import { Shared as Parent } from './shared'\n"
                    "export interface PanelProps extends Parent {}"
                ),
            },
            self.observed,
        )
        self.check_deferred(data, "shared.ts", 5)

    def test_vue_script_offset(self):
        source = f'<template/>\n<script setup lang="ts">\n{self.source}\n' + (
            "defineProps<PanelProps>()\n</script>"
        )
        self.check_deferred(report({"Panel.vue": source}, self.observed), "Panel.vue", 7)

    def test_js_props_object(self):
        obj = """export const panelProps = {
            size: Number, width: Number,
            /** @deprecated Use indicator */
            indicatorSize: Number
        }"""
        self.check_deferred(report({"props.js": obj}, self.observed), "props.js", 4)

    def test_substrings_and_other_declarations_preserve_the_hint(self):
        other = "interface Other {\n/** @deprecated */\nindicatorSize: number\n}"
        for comment in ("", "// @deprecated", "/** deprecated */", "/** @deprecatedSoon */"):
            with self.subTest(comment=comment):
                data = report(
                    {
                        "panel.ts": self.source.replace(
                            "/** @deprecated Use indicator instead. */", comment
                        ),
                        "other.ts": other,
                    },
                    self.observed,
                )
                self.assertEqual(data["summary"]["finding_types"], {"shared-spelling-hint": 1})
                self.assertFalse(data["summary"]["deferred_hints"])

    def test_member_identity_does_not_leak_between_same_line_interfaces(self):
        for panel_first in (True, False):
            one, two = ("Panel", "Other") if panel_first else ("Other", "Panel")
            code = (
                f"interface {one}Props {{size:number; width:number;\n"
                "/** @deprecated */\n"
                f"indicatorSize:number }} interface {two}Props {{size:number; width:number; "
                "indicatorSize:number}"
            )
            result = report({"index.ts": code}, self.observed)
            if panel_first:
                self.check_deferred(result, "index.ts", 3)
            else:
                self.assertEqual(result["summary"]["finding_types"], {"shared-spelling-hint": 1})

    def test_spread_order_and_unresolved_spreads(self):
        code = (
            "const old = {\n/** @deprecated */\nindicatorSize: Number}\n"
            "const current = {indicatorSize: Number}\n"
            "export const panelProps = { size:Number, width:Number,\n"
        )
        for fields, line, deferred in [
            ("...current, ...old", 3, True),
            ("...old, ...current", 4, False),
            ("/** @deprecated */\nindicatorSize:Number, ...current", 4, False),
            ("indicatorSize:Number, ...old", 3, True),
            ("...old, ...unknown", 3, False),
            ("...old, ...dynamic()", 3, False),
            ("...unknown, ...old", 3, True),
        ]:
            with self.subTest(fields=fields):
                data = report({"map.js": code + fields + "}"}, self.observed)
                if deferred:
                    self.check_deferred(data, "map.js", line)
                else:
                    (item,) = data["pages"][0]["tables"][0]["findings"]
                    self.assertEqual(item["source"], ["src/panel/map.js", line])

    def test_deprecation_follows_the_resolved_key_not_the_raw_template_spelling(self):
        for name in ("[indicatorSize]", "indicator-size", "v-model:indicator-size"):
            with self.subTest(name=name):
                data = report({"index.ts": self.source}, ["size", "width", name], ["size", "width"])
                table = data["pages"][0]["tables"][0]
                self.assertFalse(table["findings"])
                (note,) = table["unverified"]
                self.assertEqual(note["reason"], "deprecated-target")
                self.assertEqual(note["kind"], "possible-omission")

    def test_current_replacement_is_still_suggested(self):
        code = self.source.replace("size: number", "size: number\n    indicator: number")
        docs = report({"index.ts": code}, ["width", "size", "indicatorSize"], self.observed)
        row = docs["pages"][0]["tables"][0]
        (old,) = row["unverified"]
        self.assertEqual(old["field"], "indicatorSize")
        (current,) = row["findings"]
        self.assertEqual(current["field"], "indicator")
        self.assertEqual(current["check_side"], 0)

    def test_existing_exact_contract_check_still_runs(self):
        data = report(
            {"panel.ts": self.source.replace("indicatorSize: number", "indicatorSize: number[]")},
            ["size", "width", "indicatorSize"],
        )
        self.assertEqual(data["summary"]["type_checks"], 6)
        self.assertEqual(data["summary"]["finding_types"], {"type-shape": 2})
        self.assertFalse(data["summary"]["deferred_hints"])
