"""Guard local Vue setup defaults against unsafe or ambiguous bindings."""

import unittest

from propparity.crosscheck import analyze, parse
from tests.test_contracts import compare, doc

SHAPE = "interface ChipProps { n?: number }"
CALL = "withDefaults(defineProps<ChipProps>(), { n: 15 })"
BODY = SHAPE + "\nconst props = " + CALL


def sfc(body, attrs='setup lang="ts"'):
    return f"<script {attrs}>\n{body}\n</script>"


class SetupDefaults(unittest.TestCase):
    def test_numeric_boolean_and_position(self):
        source = """<template><div /></template>
<!-- <script setup>ignored</script> -->
<script lang="ts" setup>
interface ChipProps { n?: number; enabled?: boolean; tag?: string }
const props = withDefaults(defineProps<ChipProps>(), {
  n:
    -0.500,
  enabled: true,
  tag: 'ok'
})
</script>"""
        a = doc(("n", "number", "0"), ("enabled", "boolean", "false"), ("tag", "string", "1"))
        b = doc(("n", "number", "-0.5"), ("enabled", "boolean", "false"))
        result, hints = compare([("chip/Chip.vue", source)], a, b)
        self.assertEqual(result["summary"]["default_checks"], 4)
        self.assertEqual(
            [
                (h["field"], h["check_side"], h["observed"], h["expected"], h["source"])
                for h in hints
                if h["kind"] == "default-value"
            ],
            [
                ("enabled", 0, "false", "true", ["chip/Chip.vue", 8]),
                ("enabled", 1, "false", "true", ["chip/Chip.vue", 8]),
                ("n", 0, "0", "-0.5", ["chip/Chip.vue", 7]),
            ],
        )

    def test_standalone_type_alias(self):
        text = "type ChipProps = { n?: number }\n" + CALL
        result, hints = compare([("chip/Chip.vue", sfc(text, "setup"))], doc(("n", "number", "15")))
        self.assertEqual(result["summary"]["default_checks"], 2)
        self.assertEqual(hints, [])

    def test_reject_unbound_or_shadowed_macro(self):
        unsafe = [
            sfc(BODY, attrs)
            for attrs in (
                "",
                'lang="ts"',
                "data-setup",
                "setup=false",
                "setup setup",
                'setup src="./extra.ts"',
                'setup lang="js"',
                'title="setup"',
            )
        ]
        unsafe += [
            "<template>" + sfc(BODY) + "</template>",
            "<template><template>nested</template>" + sfc(BODY) + "</template>",
            "<!-- " + sfc(BODY) + " -->",
            "<script>const x = 1</script>" + sfc(BODY),
            sfc(BODY) + sfc(BODY),
            sfc(BODY + "\n" + CALL),
            sfc(BODY + "\ndefineProps<{ title: string }>()"),
            sfc(BODY + "\nconst other: ChipProps = {}"),
            sfc(BODY + "\ninterface ChipProps { extra?: string }"),
            sfc(BODY.replace("interface", "export interface")),
            sfc(BODY.replace("interface", "declare interface")),
            sfc(BODY.replace("Props {", "Props extends Other {")),
            sfc(BODY.replace("Props {", "Props<T> {")),
            sfc(BODY.replace("ChipProps>()", "ChipProps<T>>()")),
            sfc(BODY.replace("const props =", "let props =")),
            sfc(BODY.replace("const props =", "const { n } =")),
            sfc(BODY.replace("const props =", "const props = () =>")),
            sfc(BODY.replace(CALL, "wrap(" + CALL + ")")),
            sfc(BODY.replace("defineProps<", "defineProps?.<")),
            sfc(BODY.replace("withDefaults(", "withDefaults?.(")),
            sfc(BODY.replace("defineProps<", "custom.defineProps<")),
            sfc(BODY.replace("withDefaults(", "custom.withDefaults(")),
            sfc(BODY.replace("Props>()", "Props>({ n: Number })")),
            sfc(BODY.replace("withDefaults(", "withDefaults<T>(")),
            sfc(BODY.replace("n: 15 })", "n: 15 }, other)")),
            sfc(BODY.replace("ChipProps>()", "ns.ChipProps>()")),
        ]
        for name in ("withDefaults", "defineProps"):
            unsafe.extend(
                sfc(prefix + "\n" + BODY)
                for prefix in (
                    f"import {{ {name} }} from './custom'",
                    f"import {{ other as {name} }} from './custom'",
                    f"import {name} from 'vue'",
                    f"import * as {name} from './helpers'",
                    f"const {name} = helper",
                    "const { " + name + " } = helper",
                    f"function {name}() {{}}",
                    f"function shadow({name}) {{}}",
                    f"const x = () => {{ const {name} = helper }}",
                )
            )
            unsafe.append(
                sfc(f"import {{ {name} as alias }} from './mod'\n" + BODY.replace(name, "alias"))
            )
        files = [(f"case{i}/Chip.vue", text) for i, text in enumerate(unsafe)]
        files.extend((f"case/Chip.{suffix}", BODY) for suffix in ("js", "ts", "tsx", "jsx"))
        for ast, (_, text) in zip(parse(files), files):
            with self.subTest(source=text):
                self.assertFalse(ast.get("setupDefaults"))

    def test_overlapping_model_or_hyphen_alias_is_not_unique(self):
        fixtures = [
            BODY + "\nconst model = defineModel<number>('n', { default: 2 })",
            "interface ChipProps { maxSize?: number; 'max-size'?: number }\n"
            + CALL.replace("n: 15", "maxSize: 15"),
        ]
        for ast in parse([(f"case{i}/Chip.vue", sfc(v)) for i, v in enumerate(fixtures)]):
            self.assertFalse(ast.get("errors"))
            self.assertFalse(ast.get("setupDefaults"))

    def test_ambiguous_keys_and_nonliteral_values(self):
        invalid = [
            "{ n: 15, ...other }",
            "{ ...other, n: 15 }",
            "{ n: 15, 'n': 16 }",
            "{ n: 15, [key]: 2 }",
            "{ ['n']: 15 }",
            "{ n: 15, unknown: 3 }",
            "{ get n() { return 15 } }",
            "{ n() { return 15 } }",
            "{ n }",
            "config",
            "factory()",
            "{ n: 15 } as const",
        ] + [
            "{ n: " + value + " }"
            for value in (
                "true",
                "value",
                "computed(() => 1)",
                "() => 15",
                "3 * 5",
                "'15'",
                "15 as number",
            )
        ]
        sources = [BODY.replace("{ n: 15 }", item) for item in invalid]
        sources += [
            BODY.replace("n?: number", field)
            for field in (
                "n?: number; n?: number",
                "n?: number = 1",
                "n?: number; 'n'?: number",
                "n?: number; [key]: boolean",
                "n?: number | undefined",
                "n?: boolean",
                "n?: T",
                "n?: any",
                "n(): number",
            )
        ]
        files = [(f"negative{i}/Chip.vue", sfc(text)) for i, text in enumerate(sources)]
        for ast, text in zip(parse(files), sources):
            with self.subTest(source=text):
                self.assertFalse(ast["errors"])
                self.assertFalse(ast.get("setupDefaults"))

    def test_shared_import_does_not_inherit_defaults(self):
        files = [("chip/types.ts", "export " + SHAPE)]
        for name, value in (("Chip", "15"), ("Other", "27")):
            body = "import type { ChipProps } from './types'\nconst props = " + CALL.replace(
                "15", value
            )
            files.append((f"chip/{name}.vue", sfc(body)))
        result, hints = compare(files, doc(("n", "number", "30")))
        self.assertEqual(result["summary"]["default_checks"], 0)
        self.assertFalse(hints)

    def test_setup_helper_must_not_supply_a_react_fallback(self):
        source = sfc(BODY + "\nfunction Chip({n=7}:ChipProps){}")
        result, hints = compare([("chip/Chip.vue", source)], doc(("n", "number", "30")))
        self.assertEqual(result["summary"]["default_checks"], 0)
        self.assertFalse(hints)

    def test_component_and_react_defaults_do_not_mix(self):
        asts = parse(
            [
                ("chip/Chip.vue", sfc(BODY)),
                ("card/Card.vue", sfc(BODY.replace("Chip", "Card").replace("15", "16"))),
                ("tag/Tag.tsx", "interface TagProps { n?:number } function Tag({n=17}:TagProps){}"),
            ]
        )
        for comp, value, filename in [
            ("Chip", "15", "chip/Chip.vue"),
            ("Card", "16", "card/Card.vue"),
            ("Tag", "17", "tag/Tag.tsx"),
        ]:
            text = doc(("n", "number", "12")).replace("Chip", comp)
            result = analyze({f"{comp.lower()}/{k}.md": text for k in ("en", "zh")}, asts)
            self.assertEqual(result["summary"]["default_checks"], 2)
            hints = result["pages"][0]["tables"][0]["findings"]
            self.assertEqual(
                [(x["expected"], x["source"][0]) for x in hints], [(value, filename)] * 2
            )

    def test_same_member_line_different_interfaces(self):
        text = BODY.replace(SHAPE, SHAPE + " interface OtherProps { n?:number }")
        asts = parse([("chip/Chip.vue", sfc(text))])
        page = doc(("n", "number", "12")).replace("Chip", "Other")
        result = analyze({"other/en.md": page, "other/zh.md": page}, asts)
        self.assertEqual(result["summary"]["linked_tables"], 1)
        self.assertEqual(result["summary"]["default_checks"], 0)
