"""Verify the bundled TypeScript distribution byte-for-byte without network access."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "src" / "propparity" / "vendor"


def main():
    expected = json.loads((ROOT / "scripts" / "vendor-lock.json").read_text(encoding="utf-8"))
    observed = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in VENDOR.iterdir() if p.is_file()
    }
    if expected != observed:
        raise SystemExit("Bundled TypeScript files differ from scripts/vendor-lock.json")
    print("TypeScript 5.9.3 distribution and notices verified.")


if __name__ == "__main__":
    main()
