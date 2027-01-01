# PropParity

**Check localized API reference tables against the source that implements them.**

[简体中文](README.zh-CN.md) · [Download v0.7.0](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.7.0) · [How matching works](docs/matching.md) · [CI guide](docs/ci.md) · [Contributing](CONTRIBUTING.md)

Two translations can agree on the same misspelling. PropParity pairs Markdown
and MDX pages, matches their parameter tables to local TypeScript, JavaScript
or Vue declarations, and shows the lines to review. A single invocation handles
the entire repository.

[**Check a component in your browser**](https://a1729066318-dev.github.io/PropParity/?lang=en) · [Replay RSuite #5125](https://a1729066318-dev.github.io/PropParity/?lang=en#rsuite-5125)

Paste a public GitHub repository or pull request link, or open a source
file and two Markdown pages. Local files stay in your browser. Public
links use GitHub’s anonymous API and can hit its rate limit.

In the [merged Button fix](https://github.com/rsuite/rsuite/pull/5125),
the Chinese docs listed `event` before `active`. The English docs and
TypeScript put `active` first. Recheck the three files to see the warning
disappear. The browser checks one component at a time. For a full
repository comparison, use the CLI below.

## Try a local comparison

Unpack the [source ZIP](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/PropParity-0.7.0-source.zip).
With Python 3.10+, Node.js 22.13+ and Git on your PATH, run these commands
from the unpacked directory. The first scans the bundled examples. The second
shows new hints in your local checkout, including uncommitted edits.

```sh
python -I -B -S scripts/check.py examples
python -I -B -S scripts/check.py ../my-library --base-sha "$(git -C ../my-library rev-parse HEAD)"
```

Try the [three-language Vue example](docs/vue.md). All three pages say
20 items per page. The source supplies 50. One offline command shows
the exact rows and the declaration.

To replay a merged PR, add `--head-sha` and use two full commit IDs.
[Replay a repair and a missing English property](docs/pilot.md) or see
[the 24-snapshot comparison](docs/validation.md). A missing source link limits
coverage. Check the linked table count before interpreting a zero.

A new hint can come from adding a translation. A hint can disappear when
a page moves. [Try a historical comparison](docs/coverage.md) before
enabling a merge check.

## Catch new issues on pull requests

Copy [this workflow](docs/pull-request.yml) to `.github/workflows/propparity.yml`.
On `ubuntu-24.04`, the Action runs directly after checkout. No package install,
API key or comment permission is needed.

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
  with:
    fetch-depth: 2
    persist-credentials: false
- uses: a1729066318-dev/PropParity@v0.7.0
  with:
    base-sha: ${{ github.event.pull_request.base.sha }}
```

The Action compares the default PR merge checkout with its base, annotates
new findings and summarizes coverage. Existing findings stay out of the gate.
Start in advisory mode. Try a [one-off scan](docs/try-action.yml) first or
see [policies and outputs](docs/ci.md) and [six PR replays](docs/replays.md).

## A fix merged upstream

The English ProCard API omitted `checked` and `onChecked`. PropParity
found both in the Chinese table and the TypeScript declarations. The
[upstream fix](https://github.com/ant-design/pro-components/pull/9846)
explains who controls selection and which click handler runs.
[Reproduce the before-and-after check](docs/procard.md) with four files
and the released CLI.

## Cell-level checks

PropParity checks literal defaults and type shapes. If both
translations show `40` but a Vue width prop declares `default: 36`, each
affected row gets a `default-value` notice with the source line. If a table
says `Message` and the TypeScript prop is `Message[]`, `type-shape` flags
the missing array brackets. Both checks also work when just one translation
differs. See [supported forms](docs/matching.md#cell-checks).

These hints appear as GitHub notices. Use `--fail-on-findings` to make them fail a build.

## Try it on the included example

You need **Python 3.10+** and **Node.js 22.13+** on your PATH. From an unpacked source release or a checkout, run

```sh
python -m pip install .
propparity examples
```

For a prebuilt wheel, use `python -m pip install --no-index ./propparity-0.7.0-py3-none-any.whl`
in the directory containing the file. Building from source requires Hatchling.
Scanning is offline and has no pip runtime dependencies. The bundled TypeScript
parser reads text over standard input. It does not load the target project's
configuration or execute its components.

On Windows, double-click `run-windows.cmd` in the source tree and press Enter for
the demo, or drop a local checkout onto it for a Chinese-language summary.

| Demo input | Evidence | Result |
| --- | --- | --- |
| English and Chinese both say `selectdColor` | `types.ts` line 4 declares `selectedColor` | Shared spelling hint |
| Chinese says `(event, active)` | English and the callback declaration put `active` first | Callback order conflict |
| English and Japanese disagree | Japanese matches the declaration | Different names |

The [demo](examples/chip) intentionally raises three hints across two page pairs.
The default exit status is still 0 when source-linked tables were checked.

## Use it on your project

```sh
propparity ./my-library --verbose
propparity ./my-library --json > report.json
propparity ./my-library --github --fail-on-conflicts
```

`python -m propparity` works in place of the console command after installation.
Use a directory containing **both** the docs and the source files. Run from the
checkout root for repository-relative GitHub annotations. No files are rewritten.

| Option | Use |
| --- | --- |
| `--verbose` | Inspect matched declarations, ambiguous candidates and unlinked tables |
| `--json` | Capture field evidence, file paths, line numbers, skipped rows and coverage |
| `--github` | Emit GitHub Actions annotations. A shared spelling hint annotates both pages |
| `--fail-on-conflicts` | Exit 1 on different names, repeated replacements or callback order mismatches |
| `--fail-on-findings` | Exit 1 for any review hint, including possible omissions and spelling suggestions |

The three output modes are mutually exclusive. Choose at most one failure policy.
Exit 2 means no table was linked or the command could not finish. An uncovered scan
still produces a JSON report with `--json`. A command error goes to stderr.
Start with advisory use. Even the conflict checks are heuristic.

## What to expect

- Locale suffixes and directories such as `index.en-US.md`, `index.zh-CN.md` and `ja/index.md` work. An unmarked sibling can serve as a base page.
- The first column must contain a field name. The matcher looks for a type or default column and recognizes a limited set of multilingual headings.
- TypeScript props, object literals, some local imports and inheritance, Vue script blocks, and React `propTypes` are supported.
- Ambiguous matches are left unresolved. A missing row can reflect deliberate differences in scope. Generated tables, complex generics and re-exports may be skipped. Translated prose, computed defaults and general type equivalence remain outside the scanner's scope.

See the [validation notes](docs/validation.md) for the frozen corpus and sampling limits.

## Development

```sh
python -m pip install -e .
python -m unittest discover
python scripts/verify_vendor.py
```

[MIT](LICENSE) for PropParity. The bundled TypeScript compiler retains its [upstream license and notices](THIRD_PARTY_NOTICES.md).
