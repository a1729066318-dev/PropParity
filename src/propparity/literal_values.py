"""Normalize literal values for cross-checking component docs against source."""

import re

__all__ = ["normalize_literal"]

MAX_INPUT_LENGTH = 512

_HORIZONTAL_WS = " \t\u00a0\u3000"
_DECIMAL_RE = re.compile(r"(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?", re.ASCII)


def normalize_literal(text: str) -> str | None:
    """Return canonical text for a JS boolean or plain decimal literal, or None.

    Supported inputs (single-line only, length <= MAX_INPUT_LENGTH):
    - Lowercase JS booleans: ``true``, ``false``
    - Plain base-10 integers or decimals with optional leading ``-``
      (no leading zeros such as ``01`` or ``00.5``; ``0.5`` and ``-0.5`` are valid)
    - Optional surrounding horizontal whitespace and a single complete pair of
      Markdown inline-code backticks.

    Canonicalization keeps booleans distinct from numbers, preserves arbitrary
    decimal precision without using floating-point arithmetic, strips trailing
    fractional zeros, and normalizes negative zero to ``"0"``.
    """
    if not isinstance(text, str) or len(text) > MAX_INPUT_LENGTH:
        return None

    stripped = text.strip(_HORIZONTAL_WS)
    if not stripped:
        return None

    if "`" in stripped:
        if len(stripped) < 2 or not (stripped.startswith("`") and stripped.endswith("`")):
            return None
        inner = stripped[1:-1]
        if "`" in inner:
            return None
        token = inner.strip(_HORIZONTAL_WS)
        if not token:
            return None
    else:
        token = stripped

    if token == "true":
        return "true"
    if token == "false":
        return "false"

    match = _DECIMAL_RE.fullmatch(token)
    if match is None:
        return None

    sign, int_part, frac_part = match.groups()
    frac = frac_part.rstrip("0") if frac_part is not None else ""
    if int_part == "0" and not frac:
        return "0"
    if frac:
        return f"{sign}{int_part}.{frac}"
    return f"{sign}{int_part}"
