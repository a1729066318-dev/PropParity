# GitHub Action

[简体中文](ci.zh-CN.md) · [Action metadata](../action.yml) · [Replay results](replays.md)

Run PropParity after checkout in a dedicated read-only job. It compares
localized Markdown and MDX tables with declarations in the same tree. The
Action uses its bundled scanner and TypeScript parser. It needs no pip or npm
install, token input or project build. Use `ubuntu-24.04` with its default
Python and Node versions or supply Python 3.10+, Node 22.13+ and Git.

## Try one scan

Copy [try-action.yml](try-action.yml) into `.github/workflows/` on the default
branch. Choose **Actions → Try PropParity → Run workflow**. Inspect the job
summary for coverage, review locations and source evidence. This manual scan
reports existing findings. It creates no comments, commits or artifacts.

## Check pull requests

Copy [pull-request.yml](pull-request.yml) to `.github/workflows/propparity.yml`.
Give the job `contents: read` and use a regular `pull_request` event. For a
production workflow, pin both actions to reviewed full commit SHAs. The
[release notes](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.7.0)
include a pinned example.

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
  with:
    fetch-depth: 2
    persist-credentials: false
- id: parity
  uses: a1729066318-dev/PropParity@v0.7.0
  with:
    base-sha: ${{ github.event.pull_request.base.sha }}
    fail-on: never
    max-annotations: '10'
```

Keep the [default PR merge checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
so the base is one of its parents. A depth of two provides both parents.
If you override `ref`, supply a suitable local base and fetch enough history.
PropParity reads Git blobs directly. It never switches branches or fetches.
A missing commit stops the job with a diagnostic. Use a full checkout of the
scan directory. Sparse or modified working trees can change the comparison.

## Inputs and policy

| Input | Default | Meaning |
| --- | --- | --- |
| `path` | `.` | Directory relative to the workspace. Include both source and docs. |
| `base-sha` | empty | Compare to a local 40-character commit ID. Omit it to report the entire checkout. |
| `fail-on` | `never` | Advisory. Use `conflicts` for name or callback order conflicts, or `findings` for all hints. |
| `max-annotations` | `10` | Emit 0–50 file annotations, conflicts first. Counts and failure policy cover every in-scope finding. |

The default is advisory even when no tables link. Strict policies fail when
nothing links or the Git index marks missing scan inputs as `skip-worktree`.
Invalid settings, missing paths and scanner failures always fail. GitHub may limit displayed annotations. The job summary previews up
to 20 findings and uses the run's repository and SHA for links. Use the
default checkout for accurate links. One shared spelling hint can annotate
two files.

| Step output | Meaning |
| --- | --- |
| `findings` | In-scope finding count, new only when a base is set |
| `conflicts` | In-scope `different-name`, `repeated-name` and `callback-order` count |
| `existing` | Findings shared with the base, zero on a full scan |
| `dropped` | Base findings no longer reported, zero on a full scan |
| `linked-tables` | Pairs of tables linked to a source declaration in the current scan |
| `matched-fields` | Matched fields summed across the current table pairs |
| `coverage` | `uncovered` if nothing links, `partial` if either scan skipped files or had parse errors, otherwise `linked` |

### Repeated checks across languages

The numbers in JSON, the Action outputs and the exit policy refer to table
pairs. When English is paired with two other languages, the same English
cell can be checked twice. For default values, type shapes and callback order,
the terminal, annotations and summary group identical source checks. The
document location, field, source location and both values must all agree.
The group occupies one place in the preview and the annotation budget.

For a checkout placed in a subdirectory, include that directory in `path`,
for example `lib/packages`. Select one repository at a time. Use the workflow's
own repository and commit for correct file links. With `base-sha` the selected
directory needs a Git checkout inside the workspace.

### Sparse checkouts

The Action scans files on disk. In a Git workspace it also counts missing
[skip-worktree paths](https://git-scm.com/docs/git-ls-files)
inside the scan directory that match the file filters. It reports `partial`
when other tables still link and `uncovered` when none do. The default
`never` policy warns. Strict policies exit 2. Include all relevant docs and
source when checking out that directory. Files excluded by the scanner,
paths outside the directory and ordinary deletions do not trigger this check.
For local history with both commits available, the CLI can read `--base-sha`
and `--head-sha` directly from Git objects using two full commit IDs.

If coverage is partial, the warning counts files with parse errors and skipped
files separately for the current and base scans. The job summary shows up to
three paths per category and revision. File paths are kept out of this warning.

`linked` does not imply complete coverage. Inspect linked versus paired tables.
An unmatched or deleted table can also make a finding disappear. Treat
`dropped` as a review aid. Fewer linked tables trigger a separate warning.

### Coverage can change even when table counts stay the same

The CLI and the job summary flag hints that lack a comparable link in the
other revision. A link is a pair of page paths and a declaration identified
by file and name. This check ignores the order of the pages, line numbers
and headings. Other sections using that same link can still mask a loss.

In `--json` mode, `comparison.newly_linked` counts new findings with no such
link in the base. `comparison.no_longer_linked` counts dropped findings with
no such link in the current scan. Both are subsets of the original counts.
A page move or a declaration rename can affect both. See up to three former
page pairs in the job summary. [Replay an example](coverage.md).

A dropped finding and a new one may refer to the same field. When their
kinds differ and the match is unique on both sides, the summary shows
up to three examples with the base and current lines. Use `--verbose`
with `--base-sha` for the full list. Counts, annotations and exit codes
are unchanged. See [the Ant Design X example](coverage.md).

The release’s advisory workflow uses `continue-on-error: true` at job level.
Check the step result for errors. Remove that option before relying on a
failure policy. Pin actions to full commit IDs as recommended in
[GitHub's guidance](https://docs.github.com/en/actions/reference/security/secure-use#using-third-party-actions).
The release includes a [pinned example](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/propparity-advisory.yml).

## What counts as new

The scanner examines both revisions with the same implementation, so it can
flag a changed source default even if no documentation line changed. The
comparison matches page paths, affected side, declaration name and path,
source path, category, field and observed or expected values. Line movements
are ignored. Duplicate occurrences are counted separately. Renames can surface
old hints as new. A previously unlinked table can also produce new hints.

For multiple tables linked to the same declaration on a page, a unique pair
of section titles shared by both revisions takes precedence. If titles cannot
distinguish them, the scanner looks for an identical, unique set of at least
two other linked fields. Fields under review are excluded. When neither
test works, equal occurrences are matched by count. A repair can still mask
a regression in another indistinguishable table.

## Other CI systems

Install the [released wheel](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.7.0)
with `python -m pip install --no-index ./propparity-0.7.0-py3-none-any.whl`.
By default `propparity . --json` and `propparity . --github` report all current
findings. Add `--base-sha` to restrict both the output and the failure policy
to new findings, or add `--head-sha` as well to read two local commits. The
CLI returns 2 if no current tables link to source. See the
[local comparison guide](pilot.md) for exit codes and coverage checks.

[Development workflow](github-actions.yml) is an inactive example for testing
PropParity itself. For fork PRs, keep secrets out of the scan job and follow
[GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use).
See [security notes](../SECURITY.md) for input limits.
