"""Match repeated findings across revisions without depending on line numbers."""

import json
from collections import Counter

from propparity.cli import findings, locations


def _identity(page, table, item):
    declaration = table["declaration"]
    values = {key: item[key] for key in ("observed", "expected") if key in item}
    return (
        tuple(sorted(page["paths"])),
        tuple(sorted(path for path, _ in locations(page, table, item))),
        declaration["file"],
        declaration["name"],
        item["kind"],
        item["field"],
        item["source"][0],
        json.dumps(values, sort_keys=True),
    )


def partition(current, baseline):
    """Return new, existing and dropped occurrences, in scan order on each side."""
    old = [(_identity(*row), row) for row in findings(baseline)]
    available = Counter(key for key, row in old)
    new, existing = [], []
    for row in findings(current):
        key = _identity(*row)
        if available[key]:
            existing.append(row)
            available[key] -= 1
        else:
            new.append(row)
    dropped = []
    for key, row in reversed(old):
        if available[key]:
            dropped.append(row)
            available[key] -= 1
    return new, existing, dropped[::-1]
