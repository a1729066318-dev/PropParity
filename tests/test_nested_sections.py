"""Source routing for component sections with generic final headings."""

import unittest

from propparity.crosscheck import analyze, parse
from tests.test_crosscheck import table


def section(parent, title, fields):
    return f"## API\n### {parent} {{#anchor}}\n" + table(fields, title).replace("## ", "#### ", 1)


class NestedSections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ast = parse(
            [
                (
                    "lib/button/Button.ts",
                    "export interface ButtonProps {"
                    "color:string; width:string; align:string; orientation:string; size:string; shape:string}",
                ),
                (
                    "unrelated/gallery/types.ts",
                    "export interface ButtonIconProps {color:string; width:string; aligns:string}",
                ),
                ("lib/Link.ts", "export interface LinkProps {color:string; width:string}"),
                ("lib/LinkIcon.ts", "export interface LinkIconProps {color:string; width:string}"),
                (
                    "lib/form/Form.tsx",
                    "export interface FormProps {"
                    "name: string; rules: string[]; requiredMark: boolean; }",
                ),
                (
                    "lib/form/FormItem/index.tsx",
                    "interface BaseFormItemProps {"
                    "name: string; rules: string[]; }"
                    "export type FormItemProps = BaseFormItemProps & {required: boolean}",
                ),
                (
                    "lib/format/index.ts",
                    "interface FormatProps {name: string; rules: string[]; required: boolean}",
                ),
                (
                    "lib/card/Card.tsx",
                    "export interface CardProps {width: number; color: string}"
                    "export interface CardGridProps {width: number; color: string}",
                ),
                (
                    "lib/chip/Chip.tsx",
                    "export interface ChipProps {width: number; color: string}"
                    "export interface ChipLabelProps {variant: string; text: string}",
                ),
                ("lib/tree/Tree.ts", "interface TreeProps {label: string; size: number}"),
                ("lib/tree/TreeRow/a.ts", "interface TreeRowProps {label: string; size: number}"),
                ("lib/tree/TreeRow/b.ts", "interface TreeRowProps {label: string; size: number}"),
                (
                    "lib/edges/quadratic.ts",
                    "export interface QuadraticStyleProps {"
                    "controlPoint?: number; curvePosition: number; curveOffset: number}",
                ),
                (
                    "lib/upload/interface.ts",
                    "export interface UploadFile {uid: string; name: string; crossorigin: string}",
                ),
                (
                    "lib/uploader/props.ts",
                    "export interface VarFile {url: string; state: string; progress: number}",
                ),
                (
                    "lib/sender/interface.ts",
                    "export interface SenderProps {name: string; size: number; autofocus: boolean}",
                ),
            ]
        )

    def match(self, component, en, zh=None):
        docs = {f"docs/{component}/index.en.md": en, f"docs/{component}/index.zh.md": zh or en}
        result = analyze(docs, self.ast)
        self.assertEqual(result["summary"]["parse_errors"], 0)
        return result["pages"][0]["tables"][0]

    def test_child_in_subdirectory(self):
        fields = ["name", "rules", "required"]
        t = self.match(
            "form", section("FormItem", "Props", fields), section("FormItem", "属性", fields)
        )
        self.assertEqual(t["declaration"]["name"], "FormItemProps")
        self.assertEqual(t["declaration"]["hit"], 3)
        self.assertIn("required", t["evidence"])
        self.assertFalse(t["findings"])

    def test_dotted_and_flat_spelling(self):
        fields = ["name", "rules", "required"]
        t = self.match(
            "form", section("Form.Item", "Props", fields), section("FormItem", "属性", fields)
        )
        self.assertEqual(t["declaration"]["name"], "FormItemProps")

    def test_omission_inside_child_still_detected(self):
        t = self.match(
            "form",
            section("FormItem", "Props", ["name", "rules"]),
            section("FormItem", "属性", ["name", "rules", "required"]),
        )
        self.assertEqual(t["findings"][0]["kind"], "possible-omission")
        self.assertEqual(t["findings"][0]["field"], "required")

    def test_equal_parent_and_child_fields(self):
        t = self.match("card", section("CardGrid", "Props", ["width", "color"]))
        self.assertEqual(t["declaration"]["name"], "CardGridProps")

    def test_distinct_owners_do_not_force_child(self):
        t = self.match(
            "form",
            section("FormItem", "Props", ["name", "rules"]),
            section("Form", "属性", ["name", "rules"]),
        )
        self.assertEqual(t["declaration"]["name"], "FormProps")

    def test_component_name_requires_boundary(self):
        t = self.match("form", section("Format", "Props", ["name", "rules"]))
        self.assertEqual(t["declaration"]["name"], "FormProps")

    def test_more_specific_leaf_is_preserved(self):
        t = self.match("form", section("FormItem", "Form Props", ["name", "rules"]))
        self.assertEqual(t["declaration"]["name"], "FormProps")

    def test_no_matching_child_members(self):
        t = self.match("chip", section("ChipLabel", "Props", ["width", "color"]))
        self.assertEqual(t["declaration"]["name"], "ChipProps")

    def test_duplicate_child_declarations_are_ambiguous(self):
        t = self.match("tree", section("TreeRow", "Props", ["label", "size"]))
        self.assertEqual(t["status"], "ambiguous")

    def test_plural_spelling_hint_is_preserved(self):
        fields = ["controlPoints", "curvePosition", "curveOffset"]
        t = self.match("quadratic", table(fields, "Style Configuration"), table(fields, "样式配置"))
        self.assertEqual(t["findings"][0]["kind"], "shared-spelling-hint")
        self.assertEqual(t["findings"][0]["field"], "controlPoint")

    def test_case_sensitive_spelling_hint_is_preserved(self):
        t = self.match("upload", table(["uid", "name", "crossOrigin"], "UploadFile"))
        self.assertEqual(t["findings"][0]["kind"], "shared-spelling-hint")
        self.assertEqual(t["findings"][0]["field"], "crossorigin")

    def test_duplicate_and_omission_unchanged(self):
        t = self.match(
            "uploader",
            table(["url", "state", "state"], "VarFile"),
            table(["url", "state", "progress"], "VarFile"),
        )
        self.assertEqual(t["findings"][0]["kind"], "repeated-name")
        self.assertEqual(t["findings"][0]["field"], "progress")
        t = self.match("sender", table(["name", "size"]), table(["name", "size", "autofocus"]))
        self.assertEqual(t["findings"][0]["kind"], "possible-omission")
        self.assertEqual(t["findings"][0]["field"], "autofocus")

    def test_foreign_child_does_not_shadow_local_parent(self):
        fields = ["color", "width", "align", "orientation", "size", "shape"]
        t = self.match("button", section("ButtonIcon", "Props", fields))
        self.assertEqual(t["declaration"]["name"], "ButtonProps")
        self.assertEqual(t["declaration"]["hit"], 6)

    def test_child_in_own_file(self):
        t = self.match("link", section("LinkIcon", "Props", ["color", "width"]))
        self.assertEqual(t["declaration"]["name"], "LinkIconProps")
