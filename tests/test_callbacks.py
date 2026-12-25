import unittest

from propparity.crosscheck import analyze, parse
from tests.test_crosscheck import table


class Callback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ast = parse(
            [
                (
                    "ui/chip/types.ts",
                    "export interface ChipProps { active: boolean; onChange?: (active:boolean, event: Event)=>void; color:string }",
                )
            ]
        )
        cls.en = table(["active", "onChange"], "<Chip>").replace(
            "onChange | number", "onChange | (active:boolean, event: Event) => void"
        )
        cls.changed = cls.en.replace(
            "active:boolean, event: Event", "event: MouseEvent, active: boolean"
        ).replace("Type", "类型 (默认值)")

    def compare(self, a, b):
        return analyze({"ui/chip/en.md": a, "ui/chip/zh.md": b}, self.ast)["pages"][0]["tables"][0]

    def test_same(self):
        self.assertFalse(self.compare(self.en, self.en)["findings"])

    def test_marked_required(self):
        b = table([r"active \*", "color"])
        a = table(["active", "color"])
        r = self.compare(a, b)
        self.assertEqual(r["ignored"], [[], []])
        self.assertFalse(r["findings"])
        self.assertEqual(r["doc_only"], [[], []])

    def test_named(self):
        t = self.compare(self.en, self.changed)
        self.assertEqual(t["headings"][0], "Chip")
        self.assertEqual(t["findings"][0]["kind"], "callback-order")
        self.assertEqual(t["findings"][0]["expected"], ["active", "event"])
        self.assertEqual(t["findings"][0]["check_side"], 1)

    def test_both(self):
        self.assertEqual(len(self.compare(self.changed, self.changed)["findings"]), 2)

    def test_renamed(self):
        self.assertFalse(self.compare(self.en, self.changed.replace("event:", "ev:"))["findings"])

    def test_unnamed(self):
        self.assertFalse(self.compare(self.en, self.changed.replace("event:", ""))["findings"])

    def test_complex(self):
        self.assertFalse(
            self.compare(self.en, self.changed.replace("MouseEvent", "Map<A,B>"))["findings"]
        )

    def test_split(self):
        t = self.compare(
            table(["color", "active", "onChange"], "Chip"), table(["color", "active"], "公共API")
        )
        self.assertFalse(t["findings"])
        self.assertEqual(t["unverified"][0]["reason"], "different-scope")

    def test_other(self):
        t = self.compare(
            table(["color", "active", "onChange"], "Chip"),
            table(["color", "active"], "Chip") + table(["onChange"], "Other"),
        )
        self.assertFalse(t["findings"])
        self.assertEqual(t["unverified"][0]["reason"], "another-table")


if __name__ == "__main__":
    unittest.main()
