"""Run the CLI directly from an unpacked source release, with Python -I -B -S."""

import sys
from pathlib import Path


def run():
    if sys.version_info < (3, 10):
        print("PropParity requires Python 3.10 or later.", file=sys.stderr)
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from propparity.cli import main

    return main()


if __name__ == "__main__":
    raise SystemExit(run())
