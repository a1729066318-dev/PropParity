"""Run the Action from its own source tree. No pip install or checkout imports."""

import sys
from pathlib import Path


def run():
    if sys.version_info < (3, 10):
        print("::error title=PropParity::Python 3.10 or later is required.")
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from propparity.action import main

    return main()


if __name__ == "__main__":
    raise SystemExit(run())
