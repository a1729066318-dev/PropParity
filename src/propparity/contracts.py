"""Compare a narrow set of cells against positive source evidence only."""

import re
from collections import defaultdict

from propparity.literal_values import normalize_literal
from propparity.markdown_api import slug


def type_shape(text):
    """Classify simple TS forms without resolving user-defined type aliases."""
    if not text or len(text) > 180:
        return
    text = text.strip()
    if re.fullmatch(r"\x60[^\x60]+\x60", text):
        text = text[1:-1].strip()
    record = r"Record<\s*[\w.]+\s*,\s*[\w.]+\s*>"
    if re.fullmatch(record, text) or re.fullmatch(r"(?:Partial|Readonly)<" + record + ">", text):
        return "map", text
    item = re.fullmatch(r"([A-Za-z_$][\w$]*)(\[\])?", text)
    if not item or item[1] in {"any", "never", "unknown", "void", "object", "undefined", "null"}:
        return
    return ("array" if item[2] else "single"), text


def compare_type(observed, expected):
    """Return a comparable pair, or None if either spelling is inconclusive."""
    if "\x60" in expected:
        return
    doc, source = type_shape(observed), type_shape(expected)
    if not doc or not source:
        return
    a, x = doc
    b, y = source
    scalars = {"string", "boolean", "number"}
    if (
        x == y
        or ({a, b} == {"array", "single"} and x.removesuffix("[]") == y.removesuffix("[]"))
        or (x in scalars and b == "map")
        or (y in scalars and a == "map")
    ):
        return x, y


def number_or_string(text):
    """Only the literal two-member union, in either order, can confirm this check."""
    if not text or len(text) > 90:
        return False
    text = text.strip().replace(r"\|", "|")
    if re.fullmatch(r"`[^`]+`", text):
        text = text[1:-1].strip()
    return bool(re.fullmatch(r"(?:string\s*\|\s*number|number\s*\|\s*string)", text))


class Contracts:
    def __init__(self, index):
        self.defaults = defaultdict(list)
        self.bindings = defaultdict(list)
        self.numeric_unions = defaultdict(list)
        self.types = defaultdict(list)
        self.default_checks = self.type_checks = 0
        for path, ast in index.by_path.items():
            if ast["errors"]:
                continue
            for key, decl, line, value in ast.get("defaults", []):
                self.defaults[path, decl, key].append(([path, line], normalize_literal(value)))
            for key, line, text in ast.get("types", []):
                self.types[path, line, key].append(text)
            # Setup defaults belong only to this SFC's own named props declaration.
            for name, decl, key, line, value in ast.get("setupDefaults", []):
                self.bindings[path, decl, name, key].append(
                    ([path, line], normalize_literal(value))
                )
            for name, decl, key, line, value in ast.get("numericUnionDefaults", []):
                self.numeric_unions[path, decl, name, key].append(
                    ([path, line], normalize_literal(value))
                )
            for name, component, key, line, value in ast.get("bindings", []):
                block = index.lookup(path, name)
                if not block or block["label"] not in {"interface", "type"}:
                    continue
                # A helper that accepts WidgetProps is not itself Widget.
                target = {block["short"]} if block["short"] else {block["stem"], block["folder"]}
                if {slug(component), slug(component.removeprefix("Internal"))} & target:
                    self.bindings[block["path"], block["line"], block["id"], key].append(
                        ([path, line], normalize_literal(value))
                    )

    def check(self, src, values, maps):
        for key in sorted(values.keys() & (maps[0].keys() | maps[1].keys())):
            if any(len(m.get(key, [])) > 1 for m in maps):
                continue
            path, line = values[key]
            identity = path, line, key
            types = self.types.get(identity, [])
            owner = src["file"], src["line"], src["name"], key
            defaults = self.bindings.get(owner, [])
            union = self.numeric_unions.get(owner, [])
            if not src["partial"] and not defaults:
                defaults = self.defaults.get(identity, [])
            lines = [m[key][0]["line"] if key in m else None for m in maps]
            for side, m in enumerate(maps):
                if key not in m:
                    continue
                row = m[key][0]
                common = dict(
                    field=row["raw"], check_side=side, check_line=row["line"], lines=lines
                )
                if len(types) == 1 and (pair := compare_type(row.get("type"), types[0])):
                    self.type_checks += 1
                    if pair[0] != pair[1]:
                        yield dict(
                            **common,
                            kind="type-shape",
                            observed=pair[0],
                            expected=pair[1],
                            source=values[key],
                        )
                candidates = defaults
                if union and not defaults and number_or_string(row.get("type")):
                    if row.get("literal") not in ("true", "false"):
                        candidates = union
                if len(candidates) == 1 and row.get("literal") is not None:
                    position, expected = candidates[0]
                    if expected is None:
                        continue
                    self.default_checks += 1
                    if row["literal"] != expected:
                        yield dict(
                            **common,
                            kind="default-value",
                            observed=row["literal"],
                            expected=expected,
                            source=position,
                        )
