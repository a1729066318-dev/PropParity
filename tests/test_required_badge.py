import unittest

from propparity.crosscheck import analyze, parse
from propparity.markdown_api import field, tables
from tests.test_crosscheck import table


class RequiredBadgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ast = parse(
            [("data.ts", "interface EdgeData { source: number; target: number; id: number }")]
        )

    def compare(self, *fields):
        docs = {
            "data.en.md": table([*fields, "id"], "Edge Data"),
            "data.zh.md": table(["source", "target", "id"], "边数据"),
        }
        return analyze(docs, self.ast)["pages"][0]["tables"][0]

    def test_bold_required_prefix_preserves_the_field(self):
        result = self.compare("**Required** source", "**Required** target")
        self.assertEqual(result["declaration"]["name"], "EdgeData")
        self.assertEqual(result["ignored"], [[], []])
        self.assertEqual(result["findings"], [])
        self.assertEqual(field("**Required**  item-id"), ("item-id", "itemId"))
        self.assertEqual(field("**Required**\t id"), ("id", "id"))
        self.assertEqual(field("**Required** data-id"), ("data-id", "data-id"))
        self.assertEqual(field("**Required**"), ("Required", "Required"))

    def test_only_the_first_cell_names_a_field(self):
        text = (
            "| Attribute | Type | Description |\n"
            "| --- | --- | --- |\n"
            "| **Required** id | string | **Required** target |\n"
            "| Not a field | string | **Required** source |\n"
        )
        parsed = tables(text)[0]
        self.assertEqual([(r["key"], r["line"]) for r in parsed["rows"]], [("id", 3)])
        self.assertEqual(parsed["ignored"], [4])

    def test_prose_and_other_emphasis_remain_unparsed(self):
        for text in (
            "Required source",
            "*Required* source",
            "**required** source",
            "**Optional** source",
            "**Required**\nsource",
            "**Required** 3rd",
            "**Required** _",
            "**Required** `source`",
            "**Required** **source**",
            "**Required** source node",
            "**Required** source / target",
            "**Required**: source",
            "**Required** source:target",
            "**Required** source?",
            "**Required**source",
            "**Source** node",
            "**Required** <em>item</em>",
        ):
            with self.subTest(text=text):
                self.assertIsNone(field(text))

    def test_missing_or_misspelled_fields_still_surface(self):
        missing = self.compare("**Required** source")["findings"]
        self.assertEqual(
            [(i["kind"], i["field"]) for i in missing], [("possible-omission", "target")]
        )
        typo = self.compare("**Required** source", "**Required** targte")["findings"]
        self.assertEqual(len(typo), 1)
        self.assertEqual(typo[0]["kind"], "different-name")
        self.assertEqual(typo[0]["observed"], "targte")
        self.assertEqual(typo[0]["check_line"], 5)
