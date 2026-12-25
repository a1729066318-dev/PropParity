"""Cross-component, platform and spelling regressions."""

import unittest

from propparity.crosscheck import analyze, parse
from tests.test_crosscheck import table


class Routing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ast = parse(
            list(
                {
                    "lib/item/Item.tsx": "export interface ItemProps { name:string; 'aria-label':string }; Item.propTypes={name:Prop,'aria-label':Prop}",
                    "lib/range/definitions.ts": "export interface RangeProps { a:number; b:number; zoom:number }; export interface WindowProps {a:number; b:number; zoom:number; extra:number}",
                    "lib/gallery/baseProps.ts": "export default {dataList:Array,active:Boolean}",
                    "lib/gallery/index.vue": "<script>import defaults from './baseProps';export default {props:{...defaults, color:String}}</script>",
                    "lib/gallery/index.taro.vue": "<script>export default {props:{active:Boolean, dataList:Array, color:String}}</script>",
                    "lib/drop/Child.vue": "<script>export default {props:{show:Boolean, color:String}}</script>",
                    "lib/link/index.vue": "<script setup>defineProps({'data-label':String, title:String})</script>",
                }.items()
            )
        )

    def match(self, name, fields, title="Props", other=None):
        docs = {
            "lib/" + name + "/en.md": table(fields, title),
            "lib/" + name + "/zh.md": table(other or fields, title),
        }
        return analyze(docs, self.ast)["pages"][0]["tables"][0]

    def test_typed(self):
        t = self.match("item", ["name", "aria-label"])
        self.assertEqual(t["declaration"]["kind"], "interface")
        self.assertIn("aria-label", t["evidence"])
        self.assertFalse(t["findings"])

    def test_scoped_title(self):
        t = self.match("range", ["a", "b", "zoom", "extra"], "Range.Window Props")
        self.assertEqual(t["declaration"]["name"], "WindowProps")

    def test_branch(self):
        t = self.match("gallery", ["active", "color"])
        self.assertEqual(t["declaration"]["file"], "lib/gallery/index.vue")

    def test_default_props(self):
        t = self.match(
            "gallery", ["active", "color", "data-list"], "Props", ["active", "color", "dataList"]
        )
        self.assertEqual(t["evidence"]["dataList"], ["lib/gallery/baseProps.ts", 1])
        self.assertFalse(t["findings"])

    def test_skip_child(self):
        self.assertEqual(self.match("drop", ["show", "color"])["status"], "unresolved")

    def test_literal(self):
        t = self.match("link", ["title", "data-label"])
        self.assertIn("data-label", t["evidence"])
        self.assertFalse(t["findings"])


if __name__ == "__main__":
    unittest.main()
