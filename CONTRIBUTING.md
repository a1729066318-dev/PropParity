# Contributing

A useful report includes a small source declaration, two localized Markdown
tables and the expected file and line. Reduce the case to the smallest example
you can share. Say whether it is a missed finding, false positive or source
routing problem. Public project links should point to an exact commit.
Remove secrets and private paths from JSON reports.

## Prepare a change

Use a virtual environment with Python 3.10+ and Node.js 22.13+.

```sh
python -m pip install -e . "ruff==0.17.8" "build>=1,<2"
python scripts/verify_vendor.py
python -m unittest discover -v
ruff check .
ruff format --check .
node --check src/propparity/index_source.cjs
python -m build
```

Add a minimal test and a near miss that should remain silent for a new rule.
Keep source lookups generic and deterministic. Distinguish unresolved input
from a clean scan. Keep input handling read-only and avoid running code from
scanned repositories. Include the commands you ran and any untested assumptions
in your pull request. Submit changes you have the right to contribute under
the project's MIT license.

## Updating the parser

For a deliberate dependency update, obtain a specific TypeScript npm release
in a separate directory with install scripts disabled. Compare the upstream
release and its files. Copy `lib/typescript.js`, `LICENSE.txt` and
`ThirdPartyNoticeText.txt` unchanged into `src/propparity/vendor`.
Review the license notices and update `scripts/vendor-lock.json`, the version
in the verification script and the dependency notes. Run the complete test
and build checks above. Confirm a clean installation of the wheel
can scan the examples offline.
