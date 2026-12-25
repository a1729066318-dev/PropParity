import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from propparity.check_docs import compare, main

EN = "| Name | Type | Default |\n| --- | --- | --- |\n| size | number | 1 |\n| delay | number | 2 |\n"
ZH = "| 参数 | 类型 | 默认值 |\n| --- | --- | --- |\n| size | 数字 | 1 |\n| delay | 数字 | 2 |\n"


class Check(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(compare(EN, ZH)["status"], "aligned")

    def test_order(self):
        p = ZH.splitlines(True)
        self.assertEqual(compare(EN, "".join(p[:2] + p[2:][::-1]))["status"], "aligned")

    def test_missing(self):
        x = compare(EN, ZH.split("| delay")[0])
        self.assertEqual(x["only"], [dict(key="delay", side="en", lines=[4])])

    def test_typo(self):
        x = compare(EN, ZH.replace("size", "szie"))
        self.assertEqual([d["key"] for d in x["only"]], ["size", "szie"])

    def test_version(self):
        self.assertEqual(
            compare(EN.replace("size", "\x60size\x60 ***3.5.4***"), ZH)["status"], "aligned"
        )

    def test_no_edges(self):
        self.assertEqual(
            compare("\n".join(line.strip("|") for line in EN.splitlines()), ZH)["status"], "aligned"
        )

    def test_fences(self):
        for f in ["~~~", "\x60" * 3, "\x60" * 4]:
            x = compare(f + "md\n" + EN.replace("size", "foo") + f + "\n" + EN, ZH)
            self.assertEqual(x["status"], "aligned")

    def test_comment(self):
        self.assertEqual(compare("<!--\n" + EN + "-->\n", ZH)["status"], "unparsed")

    def test_bad_table(self):
        self.assertEqual(compare("no table", ZH)["status"], "unparsed")

    def test_duplicates(self):
        x = compare(EN + EN.splitlines(True)[2], ZH)
        self.assertEqual(x["duplicate_in_table"][0]["lines"], [3, 5])

    def test_separate_tables(self):
        self.assertEqual(compare(EN + "\n" + EN, ZH + "\n" + ZH)["status"], "aligned")

    def test_manual(self):
        x = compare(
            EN, ZH.replace("delay", "other") + "\n| 名称 | 参数 |\n|---|---|\n|delay|...|\n"
        )
        self.assertEqual(x["check_other_tables"][0]["key"], "delay")

    def test_different_value_only(self):
        self.assertEqual(compare(EN, ZH.replace(" 2 ", " 5 "))["status"], "aligned")

    def test_uncertain(self):
        x = compare(EN.replace("delay", "_"), ZH)
        self.assertEqual(x["unknown_rows"][0], [4])

    def test_alias(self):
        self.assertEqual(compare(EN.replace("Type", "Parameters"), ZH)["weak_headers"], [[1], []])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "one.md"
            z = Path(t) / "二.md"
            z.write_text(ZH, encoding="utf8")
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(main([str(p), str(z)]), 2)
                for data, code in [(EN, 0), (EN.replace("delay", "wait"), 1), ("no", 2)]:
                    p.write_text(data, encoding="utf-8-sig")
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main([str(p), str(z), "--json"]), code)
                        self.assertIn("status", json.loads(out.getvalue()))
                    self.assertEqual(p.read_text("utf-8-sig"), data)


if __name__ == "__main__":
    unittest.main()
