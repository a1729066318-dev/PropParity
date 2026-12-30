"""Anchor-language rows are shared, while source and pair evidence can differ."""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from propparity.action import _summary
from propparity.cli import annotations, findings, show, show_github
from propparity.crosscheck import analyze, parse
from propparity.markdown_api import tables


def trilingual():
    pages = {
        f"chip/{lang}.md": f"## Chip Props\n| {head} |\n| --- | --- | --- |\n"
        "| `delay` | `number` | `15` |\n| enabled | boolean | true |\n"
        for lang, head in (
            ("en", "Prop Name | Type | Default"),
            ("cn", "属性名 | 类型 | 默认值"),
            ("fr", "Nom de propriété | Type | Valeur par défaut"),
        )
    }
    body = """<script setup lang="ts">
interface ChipProps { delay?: number; enabled?: boolean }
const p = withDefaults(defineProps<ChipProps>(), { delay: 15000, enabled: true })
</script>"""
    return analyze(pages, parse([("chip/Chip.vue", body)]))


def table(header, row="delay | number | 1"):
    return tables(f"## Chip\n| {header} |\n| --- | --- | --- |\n| {row} |")


class LocaleTableTests(unittest.TestCase):
    def test_exact_english_and_french_headers(self):
        for field, literal in (
            ("Prop Name", "Default"),
            ("`Prop Name`", "Default Value"),
            ("Nom de propriété", "Valeur par défaut"),
            ("NOM DE PROPRIÉTÉ", "Valeur\u00a0par\u00a0défaut"),
        ):
            with self.subTest(field=field):
                t = table(f"{field} | Type | {literal}", "delay | number | `1.0`")
                self.assertEqual(len(t), 1)
                self.assertEqual(t[0]["rows"][0]["type"], "number")
                self.assertEqual(t[0]["rows"][0]["literal"], "1")

    def test_unrelated_columns_do_not_become_properties(self):
        self.assertEqual(table("Project Name | Type | Example"), [])
        self.assertEqual(table("Nom du projet | Type | Description"), [])
        self.assertEqual(table("Nom de propriété | Version | Description"), [])
        self.assertEqual(table("Prop Name | Notes | Example"), [])
        self.assertIsNone(table("Other | Type | Valeur par défaut")[0]["rows"][0]["literal"])
        self.assertIsNone(
            table("Prop Name | Type | Default", "delay | number")[0]["rows"][0]["type"]
        )
        self.assertIsNone(
            table("Nom de propriété | Valeur par défaut | Default")[0]["rows"][0]["literal"]
        )

    def test_each_pair_retains_its_own_source_evidence(self):
        result = trilingual()
        stats = result["summary"]
        self.assertEqual(stats["linked_tables"], 2)
        self.assertEqual(stats["default_checks"], 8)
        self.assertEqual(stats["type_checks"], 8)
        self.assertEqual(stats["finding_types"], {"default-value": 4})
        self.assertEqual(
            sorted(
                (p["paths"][v["check_side"]], v["check_line"], v["source"][1])
                for p, t, v in findings(result)
            ),
            [(f"chip/{lang}.md", 4, 3) for lang in ("cn", "en", "en", "fr")],
        )

    def test_repeated_anchor_has_one_annotation_per_file(self):
        result = trilingual()
        records = list(findings(result))
        notices = list(annotations(records, Path("docs")))
        self.assertEqual(len(notices), 3)
        for lang in ("en", "cn", "fr"):
            self.assertEqual(sum(f"docs/chip/{lang}.md,line=4" in row for row in notices), 1)
        self.assertEqual(len(list(findings(result))), 4)
        for fn, args in ((show, (result,)), (show_github, (result, Path.cwd()))):
            out = io.StringIO()
            with redirect_stdout(out):
                fn(*args)
            self.assertEqual(out.getvalue().count("default-value:"), 3)
            self.assertIn("4 review hints", out.getvalue())
            self.assertIn("3 distinct", out.getvalue())

    def test_action_preview_counts_pairs_and_lists_distinct_rows(self):
        result = trilingual()
        text = _summary(
            {"coverage": "linked", "conflicts": 0},
            result["summary"],
            None,
            list(findings(result)),
            Path("."),
            "never",
            {},
            [],
            [],
        )
        self.assertIn("Findings · 4", text)
        self.assertIn("3 distinct", text)
        self.assertEqual(text.count("default-value:"), 3)
        self.assertEqual(text.count("chip/en.md"), 1)

    def test_keep_different_conclusions_and_counterparts(self):
        page, table_data, item = next(iter(findings(trilingual())))
        rows = [(page, table_data, item)]
        for extra in (
            {"check_line": 8},
            {"field": "duration"},
            {"expected": "8"},
            {"observed": "8"},
            {"source": ["chip/Other.vue", 3]},
            {"source": ["chip/Chip.vue", 12]},
            {"kind": "type-shape", "observed": "string", "expected": "number"},
        ):
            rows.append((page, table_data, {**item, **extra}))
        self.assertEqual(len(list(annotations(rows, Path()))), len(rows))
        missing = {
            "kind": "possible-omission",
            "field": "delay",
            "check_side": 0,
            "source": ["chip/Chip.vue", 3],
        }
        rows = [
            ({"paths": ["chip/en.md", other]}, table_data, missing)
            for other in ("chip/cn.md", "chip/fr.md")
        ]
        self.assertEqual(len(list(annotations(rows, Path()))), 2)


if __name__ == "__main__":
    unittest.main()
