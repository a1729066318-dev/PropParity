import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from propparity.crosscheck import analyze, discover, parse
from propparity.markdown_api import groups, identity, pair_tables, tables


def table(keys, heading="Props"):
    return f"## {heading}\n| Name | Type | Default |\n| --- | --- | --- |\n" + "".join(
        f"| {k} | number | 0 |\n" for k in keys
    )


class Docs(unittest.TestCase):
    def test_language_patterns(self):
        for p in [
            "button/en-US.md",
            "button/index.en_US.md",
            "button/demos/enUS/index.md",
            "en/widgets/button.md",
            "docs/en/button/README.md",
            "docs/button.en-GB.md",
        ]:
            self.assertEqual(identity(p)[1:], ("en", "button"))

    def test_three(self):
        pairs, skipped = groups(
            ["ui/button/index.md", "ui/button/index.zh.md", "ui/button/index.ja.md"]
        )
        self.assertEqual(len(pairs), 2)
        self.assertFalse(skipped)

    def test_ambiguous(self):
        p, s = groups(["ui/a/index.en.md", "ui/a/index.en-US.md", "ui/a/index.zh.md"])
        self.assertFalse(p)
        self.assertEqual(s[0]["reason"], "ambiguous-locale")

    def test_fenced(self):
        t = table(["oops"])
        self.assertEqual(tables("~~~markdown\n" + t + "~~~\n<!--\n" + t + "-->\n"), [])

    def test_multilingual(self):
        for h in [
            "| 属性 | 类型 | 默认值 |",
            "| 名前 | 型 | 初期値 |",
            "| 이름 | 타입 | 기본값 |",
            "| Prop | Type | Défaut |",
        ]:
            self.assertEqual(
                tables(table(["x"]).replace("| Name | Type | Default |", h))[0]["rows"][0]["key"],
                "x",
            )

    def test_ignore_events(self):
        self.assertFalse(tables(table(["err"], "Events")))

    def test_scoped(self):
        a, b = pair_tables(
            tables(table(["x", "y"], "First") + table(["x", "z"], "Other")),
            tables(table(["x", "z"], "Other") + table(["x", "y"], "First")),
        )
        self.assertEqual(len(a), 2)
        self.assertFalse(b)
        self.assertTrue(all(x["title"] == y["title"] for x, y in a))

    def test_ambiguous_tables(self):
        t = table(["x", "y"])
        self.assertFalse(pair_tables(tables(t + t), tables(t))[0])

    def test_skips_dirs(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "node_modules").mkdir()
            (d / "node_modules" / "fake.ts").write_text("throw 1")
            (d / "real.md").write_text("ok")
            self.assertEqual(discover(d)[1], [])

    def test_angular_syntax(self):
        self.assertEqual(tables(table(["[nzData]"]))[0]["rows"][0]["key"], "nzData")


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = {
            "src/banner/Banner.tsx": "export type BannerProps = {id:string; name:string; onSubmit?:()=>void; autoEscape:boolean; maxAge?: number};",
            "src/card/Card.vue": '<template><div/></template>\n<script setup lang="ts">\nconst p=defineProps<{foo?:boolean;\n bar:string}>()\n</script>',
            "src/toggle/types.ts": "export interface Base { size: number; color:string; limit:number; }",
            "src/toggle/index.tsx": "import type {Base as B} from './types'; export type ToggleProps=Pick<B,'size'|'color'> & {open:boolean};",
            "src/bar/Bar.vue": "<script>export default {props: {checked: Boolean, bar: String}}</script>",
            "src/spin/props.ts": "const mix={size:Number}; export const spinProps={...mix, show: Boolean, opts:{type:Object,default:{bad:true}}};",
            "src/tree/a.ts": "export interface TreeProps {size:number; checked:boolean;}",
            "src/tree/b.ts": "export interface TreeProps {size:number; checked:boolean;}",
            "src/inner/Inner.ts": "export interface InnerProps {foo:number; bar:string;}",
            "src/outer/Outer.ts": "export interface OuterProps {foo:number; bar:string;}",
            "src/test-only/untrusted.ts": 'throw new Error("never execute")',
            "src/list/list.ts": "export interface ListProps extends Parent {active:boolean; value?:string;}",
            "src/old/item.js": "Item.propTypes={size:Prop, title:Prop};",
            "src/err/bad.ts": "export interface BadProps { broken !!!",
            "src/flag/Flag.ts": "interface Base {key:string;id:number}; export interface FlagProps extends Base {active:boolean;}",
            "src/loader/Loader.vue": '<script setup lang="ts">\nimport type {LoaderProps} from "./types"\nconst props=defineProps<LoaderProps>()\n</script>',
            "src/loader/types.ts": "export interface LoaderProps { pending:boolean; duration:number; }",
            "src/panel/Props.ts": "interface B {a:string;b:string;c:string}; export type PanelProps=Omit<B,'b'> & {d:boolean}",
        }
        cls.ast = parse(list(cls.src.items()))

    def result(self, c, en, zh=None):
        zh = en if zh is None else zh
        docs = {f"src/{c}/docs/en-US.md": table(en), f"src/{c}/docs/zh-CN.md": table(zh)}
        return analyze(docs, self.ast)["pages"][0]["tables"][0]

    def test_vue_sfc(self):
        self.assertEqual(
            self.result("card", ["foo", "bar"])["evidence"]["bar"], ["src/card/Card.vue", 4]
        )

    def test_vue_options(self):
        self.assertEqual(self.result("bar", ["checked", "bar"])["status"], "matched")

    def test_exported_types(self):
        r = self.result("toggle", ["size", "color", "open", "limit"])
        self.assertEqual(r["evidence"]["size"][0], "src/toggle/types.ts")
        self.assertNotIn("limit", r["evidence"])

    def test_spread(self):
        r = self.result("spin", ["size", "show", "opts", "bad"])
        self.assertIn("size", r["evidence"])
        self.assertNotIn("bad", r["evidence"])

    def test_ambiguous_source(self):
        self.assertEqual(self.result("tree", ["size", "checked"])["status"], "ambiguous")

    def test_path(self):
        self.assertEqual(self.result("outer", ["foo", "bar"])["declaration"]["name"], "OuterProps")

    def test_unknown_component(self):
        self.assertEqual(self.result("missing", ["foo", "bar"])["status"], "unresolved")

    def test_partial(self):
        self.assertTrue(self.result("list", ["active", "value"])["declaration"]["partial"])

    def test_js(self):
        self.assertEqual(self.result("item", ["size", "title"])["status"], "matched")

    def test_untouched(self):
        self.assertEqual(sum(bool(a["errors"]) for a in self.ast), 1)

    def test_extends(self):
        self.assertIn("key", self.result("flag", ["key", "id", "active"])["evidence"])

    def test_imported_vue(self):
        self.assertIn("pending", self.result("loader", ["pending", "duration"])["evidence"])

    def test_omit(self):
        x = self.result("panel", ["a", "b", "d"])
        self.assertNotIn("b", x["evidence"])
        self.assertIn("a", x["evidence"])

    def test_rename(self):
        x = self.result("banner", ["id", "name", "auto-escape"], ["id", "name", "auto-espace"])
        self.assertEqual(x["findings"][0]["kind"], "different-name")
        self.assertFalse(x["unverified"])

    def test_dup(self):
        x = self.result("banner", ["id", "name", "auto-escape"], ["id", "name", "name"])
        self.assertEqual(x["findings"][0]["kind"], "repeated-name")

    def test_both_wrong(self):
        r = self.result("banner", ["id", "name", "auto-espace"])
        self.assertEqual(r["findings"][0]["kind"], "shared-spelling-hint")

    def test_different_changes(self):
        r = self.result("banner", ["id", "name", "auto-escape"], ["id", "name", "other"])
        self.assertEqual([f["kind"] for f in r["findings"]], ["possible-omission"])

    def test_missing(self):
        self.assertEqual(
            self.result("banner", ["id", "name", "max-age"], ["id", "name"])["findings"][0]["kind"],
            "possible-omission",
        )

    def test_reordered(self):
        self.assertEqual(self.result("banner", ["id", "name"], ["name", "id"])["findings"], [])

    def test_kebab(self):
        self.assertEqual(
            self.result("banner", ["id", "name", "max-age"], ["id", "name", "maxAge"])["findings"],
            [],
        )

    def test_no_shadow_suggestion(self):
        self.assertFalse(
            self.result("banner", ["id", "name", "auto-espace", "auto-escape"])["findings"]
        )


if __name__ == "__main__":
    unittest.main()
