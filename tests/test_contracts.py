import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from propparity.cli import CONFLICTS, show_github
from propparity.contracts import compare_type
from propparity.crosscheck import analyze, parse
from propparity.literal_values import normalize_literal
from propparity.markdown_api import tables


def doc(*rows):
    return "## Chip Props\n| Prop | Type | Default |\n| --- | --- | --- |\n" + "".join(
        f"| {k} | {t} | {v} |\n" for k, t, v in rows
    )


def compare(files, a, b=None):
    if isinstance(files, str):
        files = [("chip/index.tsx", files)]
    zh = (b if b is not None else a).replace("Prop | Type | Default", "属性 | 类型 | 默认值")
    result = analyze({"chip/en.md": a, "chip/zh.md": zh}, parse(files))
    assert result["summary"]["parse_errors"] == 0
    assert result["summary"]["linked_tables"] == 1
    return result, result["pages"][0]["tables"][0]["findings"]


class Tokens(unittest.TestCase):
    def test_tagged_heading(self):
        text = doc(("width", "number", "5")).replace("Chip Props", "\x60<Chip>\x60 Props")
        self.assertEqual(tables(text)[0]["title"], "Chip")

    def test_wrong_columns(self):
        text = doc(("onEvent", "(a:string,b:string) => void", "5"))
        for bad in (
            text.replace("Prop |", "Description |"),
            text.replace(" | 5 |", " | 5 | extra |"),
        ):
            row = tables(bad)[0]["rows"][0]
            self.assertIsNone(row["literal"])
            self.assertIsNone(row["type"])
            self.assertEqual(row["parameters"], [])

    def test_decimal_and_boolean(self):
        for raw, out in [
            ("\x60true\x60", "true"),
            (" false ", "false"),
            ("-0.0", "0"),
            ("-1.500", "-1.5"),
            ("0.0000000000000000000100", "0.00000000000000000001"),
        ]:
            self.assertEqual(normalize_literal(raw), out)
        self.assertNotEqual(normalize_literal("false"), normalize_literal("0"))

    def test_unknown(self):
        for v in [
            "",
            "-",
            "True",
            "'true'",
            "0x10",
            "01",
            "1e3",
            "1_000",
            "1px",
            "1\n",
            "[1]",
            "1 or 2",
            "1+1",
            "\x60\x601\x60\x60",
            "null",
            "NaN",
            "2" * 513,
            "\u1680false",
            "\x1f1",
            "1<!-- -->",
        ]:
            self.assertIsNone(normalize_literal(v), v)

    def test_layout(self):
        for header in [
            "Type | Description",
            "Type | 只读值",
            "Type (Default) | Notes",
            "Default | Default",
        ]:
            page = doc(("n", "number", "9")).replace("Type | Default", header)
            self.assertIsNone(tables(page)[0]["rows"][0]["literal"])
        broken = doc(("n", "x | y", "9"))
        self.assertIsNone(tables(broken)[0]["rows"][0]["literal"])

    def test_type_boundaries(self):
        for a, b in [
            ("Item", "Other[]"),
            ("string", "string | string[]"),
            ("any", "any[]"),
            ("1", "number"),
            ("boolean", "number"),
            ("string", "React.ReactNode"),
            ("T", "ReadonlyArray<T>"),
            ("number", "Record<A, string> | null"),
            ("string[]", "\x60string\x60"),
        ]:
            self.assertIsNone(compare_type(a, b))


class SourceChecks(unittest.TestCase):
    def test_legacy_or_nested(self):
        for declaration in [
            "function Chip({n=3}:ChipProps){} Chip.defaultProps = {n:5}",
            "const Chip=({n=3}:ChipProps)=>null; Chip['defaultProps']={n:5}",
            "function demo(){const Chip=({n=3}:ChipProps)=>null}",
        ]:
            r, hints = compare(
                "interface ChipProps {n:number}\n" + declaration, doc(("n", "number", "5"))
            )
            self.assertEqual(r["summary"]["default_checks"], 0)
            self.assertFalse(hints)

    def test_shared_vue_default(self):
        files = [
            (
                "chip/Chip.vue",
                "<template></template>\n<script setup>\nconst v=defineProps({\nwidth:{type:Number,\n default:36}})\n</script>",
            )
        ]
        r, hints = compare(files, doc(("width", "number", "\x6040\x60")))
        self.assertEqual(r["summary"]["default_checks"], 2)
        self.assertEqual([x["check_side"] for x in hints], [0, 1])
        for x in hints:
            self.assertEqual(x["source"], ["chip/Chip.vue", 5])
            self.assertEqual(
                (x["kind"], x["observed"], x["expected"]), ("default-value", "40", "36")
            )
        out = io.StringIO()
        with redirect_stdout(out):
            show_github(r, Path.cwd())
        self.assertIn("::notice file=chip/zh.md,line=4", out.getvalue())
        self.assertFalse(CONFLICTS.intersection(r["summary"]["finding_types"]))

    def test_vue_alias_and_normalization(self):
        code = """export const chipProps={
            offset:{type:Number,default:-0.5}, active:{type:Boolean, default:true}
        } as const
        export type ChipProps = ExtractPropTypes<typeof chipProps>"""
        a = doc(("offset", "number", "-0.50"), ("active", "boolean", "false"))
        r, hints = compare(code, a, a.replace("false", "true"))
        self.assertEqual(r["summary"]["default_checks"], 4)
        self.assertEqual([(x["field"], x["check_side"]) for x in hints], [("active", 0)])

    def test_skip_unsafe_evidence(self):
        props = [
            "width:{type:Number,default:3},...extra",
            "width:{type:Number,default:3,...extra}",
            "width:{type:Number,default:3,default:4}",
            "width:{type:Number,default:3,[key]:1}",
            "width:{type:Number, default:3}, width: Number",
        ]
        props += [
            "width:{type:Number,default:" + v + "}"
            for v in ["() => 1", "getSize()", "undefined", "0x10", "10 * 2", "'4'", "true"]
        ]
        for prop in props:
            r, _ = compare("export const chipProps={" + prop + "}", doc(("width", "number", "5")))
            self.assertEqual(r["summary"]["default_checks"], 0, prop)

    def test_react_through_import(self):
        files = [
            ("chip/types.ts", "export interface ChipProps {delay?:number}"),
            (
                "chip/index.tsx",
                "import {ChipProps} from './types'\nconst Chip: React.FC<ChipProps> = props => {\nconst {delay: ms=20}=props;return null;}",
            ),
        ]
        r, hints = compare(files, doc(("delay", "number", "10")), doc(("delay", "number", "20")))
        self.assertEqual(r["summary"]["default_checks"], 2)
        self.assertEqual([x["source"] for x in hints], [["chip/index.tsx", 3]])

    def test_react_forward_ref(self):
        code = """interface ChipProps { open?:boolean }
        const InternalChip=React.forwardRef<HTMLButtonElement, ChipProps>(({open=true},ref)=>null);"""
        r, hints = compare(code, doc(("open", "boolean", "false")))
        self.assertEqual(len(hints), 2)
        self.assertEqual(r["summary"]["default_checks"], 2)

    def test_no_untyped_or_unrelated_bindings(self):
        for s in [
            "function Other({n=3}:ChipProps){}",
            "const Chip=({n=3})=>null",
            "function Chip(props:ChipProps){const {n=3}=config}",
            "function Chip({n=3}:ChipProps){} function InternalChip({n=4}:ChipProps){}",
        ]:
            r, _ = compare("interface ChipProps {n:number}\n" + s, doc(("n", "number", "5")))
            self.assertEqual(r["summary"]["default_checks"], 0, s)

    def test_type_shape(self):
        code = "interface ChipProps{ rows?: Row[]; owner?: Account; names?: Partial<Record<Part,string>> }"
        a = doc(("rows", "Row", "-"), ("owner", "Account[]", "-"), ("names", "\x60string\x60", "-"))
        b = doc(("rows", "Row[]", "-"), ("owner", "Account", "-"))
        _, hs = compare(code, a, b)
        self.assertEqual(
            [(x["field"], x["check_side"]) for x in hs if x["kind"] == "type-shape"],
            [("names", 0), ("owner", 0), ("rows", 0)],
        )
        self.assertIn("possible-omission", [x["kind"] for x in hs])
        _, hs = compare(code, b, b)
        self.assertEqual(hs, [])

    def test_repeated_skip(self):
        a = doc(("rows", "Row", "-"), ("rows", "Row", "-"))
        r, _ = compare("interface ChipProps{rows:Row[]}", a)
        self.assertEqual(r["summary"]["type_checks"], 0)

    def test_reserved_hyphens(self):
        a = doc(("data-filter", "string", "-"), ("name", "string", "-"), ("count", "number", "-"))
        _, hs = compare("interface ChipProps{dataFilter:string; name:string; count:number}", a)
        self.assertEqual(hs, [])
