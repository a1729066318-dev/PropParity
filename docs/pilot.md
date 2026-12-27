# Check a pull request without changing your checkout

[简体中文](pilot.zh-CN.md) · [Action setup](ci.md) · [Snapshot counts](snapshots.csv) · [Commit comparisons](comparisons.csv)

A maintainer reviewing a component change often wants to know which hints
appeared in that change. PropParity 0.6 compares a working directory to a
local Git commit, or reads both revisions directly from the local object
database. It does not switch branches, stage files or install dependencies.

## Review your changes

Use Git, Python 3.10+ and Node.js 22.13+. From the unpacked PropParity source
directory, point the command at a separate project. The example works in
Bash and PowerShell. Replace `../my-library` with the checkout to inspect.

```sh
python -I -B -S scripts/check.py ../my-library --base-sha "$(git -C ../my-library rev-parse HEAD)"
```

A working-directory scan includes supported files on disk, including
uncommitted and untracked ones. To test a pull request, use the exact base
and merge-result SHAs that the CI job is comparing. Both objects must be
available locally. A shallow clone can be missing the parent. With the wheel
installed, replace `python -I -B -S scripts/check.py` with `propparity`.

On Windows, large Git requests use an automatically closed temporary file
containing object IDs only. See [runtime details](../SECURITY.md).

## Reproduce a repair

The [ProCard change](https://github.com/ant-design/pro-components/pull/9846)
added `checked` and `onChecked` to the English API. Use an empty scratch
directory next to PropParity. Only the explicit `git fetch` commands in this
guide require network access. They download public revisions without checking
out the project or running its code.

```sh
git init -q ../pp-procard
git -C ../pp-procard fetch --no-tags --depth=1 https://github.com/ant-design/pro-components.git 9e75c607d1ad95011a7eab7a774d106ba2634906 368a31ceed4cb6a38695623661ca259281381687
python -I -B -S scripts/check.py ../pp-procard --base-sha 9e75c607d1ad95011a7eab7a774d106ba2634906 --head-sha 368a31ceed4cb6a38695623661ca259281381687 --fail-on-findings
```

Expect **0 new, 4 existing, 2 no longer reported**. The command returns 0.
Swap the two SHAs and it reports the two missing properties with exit 1.
Both directions link 43 table pairs and 404 fields.

## Why the parent matters

In [X Vue #536](https://github.com/wzc520pyfm/ant-design-x-vue/pull/536),
the merged tree has a [Chinese Sender row](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/docs/component/sender.md#L210)
and a [source declaration](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/packages/components/sender/interface.ts#L148)
for `autofocus`. The [English table](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/docs/en/component/sender.md#L195)
omits that row. Compare the same merge against each parent.

```sh
git init -q ../pp-sender
git -C ../pp-sender fetch --no-tags --depth=2 https://github.com/wzc520pyfm/ant-design-x-vue.git 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
python -I -B -S scripts/check.py ../pp-sender --base-sha a95ce251e952006d1efbd85adf3e6b03a6231429 --head-sha 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
python -I -B -S scripts/check.py ../pp-sender --base-sha b7cb6347474c346e929652b0979403cf5f469ea5 --head-sha 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
```

| Base revision | Linked table pairs in base | New | Existing | No longer reported |
| --- | ---: | ---: | ---: | ---: |
| First parent, main | 0 | 1 | 0 | 0 |
| Second parent, dev | 65 | 0 | 1 | 0 |

Both comparisons link 65 of 96 table pairs and 429 fields in the merge. The
first parent lacked the English page. The second already contained the gap.
The hint became visible on main when the two versions could be compared.
A new hint alone cannot tell you who introduced a discrepancy.

## Read the result

- `--json` keeps the current table inventory and coverage. With `--base-sha`,
  `pages[].tables[].findings`, `summary.finding_types` and
  `summary.pairs_with_findings` count new hints only. `comparison` records
  `base_sha`, `head_sha` (null for working files), `new`, `existing`, `dropped`
  and `base_summary`. Without a base the full-scan format is unchanged.
- `--github` annotates new findings. Run it against the revision displayed in
  the PR. A warning about partial coverage, fewer linked tables or a base with
  no linked tables deserves review even when no findings remain.
- The CLI exits 0 for a covered scan under the default policy, 1 when a
  selected failure policy matches new hints, and 2 on invalid input, execution
  errors or no linked tables in the current scan. `--fail-on-conflicts`
  covers name, repetition and callback-order conflicts. `--fail-on-findings`
  includes advisory hints. The [Action](ci.md) defaults to advisory mode.

## Scope of the published data

[Snapshots](snapshots.csv) cover selected source and Markdown files from 24
pinned public trees. The same inputs were scanned locally with 0.5.0 and
0.6.0. Counts refer to table pairs and fields within them. A property can
appear in several tables or languages. Differences in sample selection,
supported formats and unlinked tables limit generalization.

The 24 scans linked 2,441 of 4,104 paired tables and 23,439 fields. In
RSuite, 134 more type cells and seven more defaults could be checked. In G6,
two `Required` badge false positives disappeared. Hints across the set fell
from 103 to 101. Four files in NG-ZORRO had parse errors in both versions.

[Comparisons](comparisons.csv) separate known repairs, controlled reverse
checks, X Vue's two parents and an independently selected group of 40 merged
changes. For each of ProComponents, RSuite, Ant Design X and Varlet, the
selection started from a frozen list of 60 recently updated merged PRs.
We sorted by merge time and took the first ten eligible changes per project
before looking at scanner output. We required a GitHub User author, the default
target branch, 1–100 changed paths, a merge commit with a first parent and
at least one relevant path. Our own fixes were excluded.

| Project | Eligible path prefixes |
| --- | --- |
| ProComponents | `site/en-US/components/`, `site/zh-CN/components/`, `src/` |
| RSuite | `docs/pages/components/`, `src/` |
| Ant Design X | `packages/x/components/` |
| Varlet | `packages/varlet-ui/src/` |

Of the 40 selected merges, none produced a new hint. Seven comparisons
had partial coverage because 16 files in the older RSuite trees could not be
parsed. Separately, the six known repairs dropped 11 hints in total. Reversing
those changes recovered all 11. The X Vue case above is separate from both
groups.

The path filters select changes. Each comparison scans both trees. The
[earlier repair notes](replays.md) identify the PR merge previews, which
GitHub can regenerate or remove. Counts measure output on these revisions.
They do not establish a false-positive rate, general recall or external use.
