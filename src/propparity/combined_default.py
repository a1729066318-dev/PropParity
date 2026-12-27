"""Split simple scalar defaults from combined Markdown type cells."""

import re

_HORIZONTAL_WS = " \t\u00a0\u3000"
_CELL = re.compile(
    r"(?P<kind>boolean|number|`boolean`|`number`)"
    rf"[{_HORIZONTAL_WS}]+"
    r"(?P<tick>`?)(?P<suffix>\([^)]+\)|（[^）]+）)(?P=tick)"
)
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")


def split_combined_cell(cell: str) -> tuple[str, str] | None:
    """Return the original type spelling and unnormalized literal, if unambiguous."""
    if not isinstance(cell, str) or len(cell) > 512:
        return None

    match = _CELL.fullmatch(cell.strip(_HORIZONTAL_WS))
    if not match:
        return None

    kind = match["kind"]
    literal = match["suffix"][1:-1]
    if kind.strip("`") == "boolean":
        if literal not in ("true", "false"):
            return None
    elif not _NUMBER.fullmatch(literal):
        return None
    return kind, literal
