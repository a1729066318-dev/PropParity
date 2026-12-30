# Did this change introduce the problem?

[简体中文](coverage.zh-CN.md) · [Results in both directions](coverage.csv) · [Action guide](ci.md)

Try a command in an existing clone with both commits available.
Unpack the [0.7.0 ZIP](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/PropParity-0.7.0-source.zip)
beside the repository. You need Python 3.10+, Node.js 22.13+ and Git.
No dependency install, branch switch or CI change is needed.

## Varlet · A second row uses the same name

From the root of [Varlet](https://github.com/varletjs/varlet), run

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py packages/varlet-ui/src/uploader --base-sha b991f6f0329c12cc21042174f275e6ac5396b674 --head-sha c5daa19b1e6b8699c60438f11ef76b13258a0704
```

Expect one new `repeated-name` hint, no existing hints and one of two
table pairs linked. The [English table](https://github.com/varletjs/varlet/blob/c5daa19b1e6b8699c60438f11ef76b13258a0704/packages/varlet-ui/src/uploader/docs/en-US.md#L368-L369)
calls both status and numeric progress `state`. The
[declaration](https://github.com/varletjs/varlet/blob/c5daa19b1e6b8699c60438f11ef76b13258a0704/packages/varlet-ui/src/uploader/props.ts#L10)
uses `progress` for the latter. The table pair was already linked in the base.

## G6 · An older mistake becomes visible in both languages

From the root of [G6](https://github.com/antvis/G6), run

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py packages --base-sha d0092b1778318315f480fafaeb55f03bf6bb5ae0 --head-sha 282d0b2bc235fb7e11a0750da847d695c2590935
```

Expect one new `shared-spelling-hint`, two existing hints and 46 of 137 table
pairs linked. Before [#7103](https://github.com/antvis/G6/pull/7103), the
[Chinese row](https://github.com/antvis/G6/blob/d0092b1778318315f480fafaeb55f03bf6bb5ae0/packages/site/docs/manual/element/edge/build-in/Quadratic.zh.md#L25)
already said `controlPoints`. The [English heading](https://github.com/antvis/G6/blob/d0092b1778318315f480fafaeb55f03bf6bb5ae0/packages/site/docs/manual/element/edge/build-in/Quadratic.en.md#L11)
used the singular. The new [English table](https://github.com/antvis/G6/blob/282d0b2bc235fb7e11a0750da847d695c2590935/packages/site/docs/manual/element/edge/build-in/Quadratic.en.md#L25)
repeats the plural, while the [source](https://github.com/antvis/G6/blob/282d0b2bc235fb7e11a0750da847d695c2590935/packages/g6/src/elements/edges/quadratic.ts#L20)
uses `controlPoint`. This is when the two tables become comparable.

## Check the reverse

Swap the commit IDs and append `--json`. In both cases `comparison.dropped`
is 1. Only G6 has `comparison.no_longer_linked` equal to 1. Its old page pair
no longer links to that declaration, so the missing hint cannot establish a fix.

These are local replays of selected public commits. The projects have not
been counted as users on the basis of these tests.

## Ant Design X · The same field needs a different check

From the repository root, compare the base and merge commits of
[#1818](https://github.com/ant-design/x/pull/1818). The last lines of the
verbose report explain what changed.

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py . --base-sha 8bc7a8d8255df78be8db3a0feeb30f3e8c6d3d80 --head-sha 977e5fcc0dd7b56e100f81a30fec24c0817d98bc --verbose
```

Each direction reports one new, one existing and one dropped finding.
The [Chinese table](https://github.com/ant-design/x/blob/8bc7a8d8255df78be8db3a0feeb30f3e8c6d3d80/packages/x/components/code-highlighter/index.zh-CN.md#L40) listed `classNames` as `string`. After the merge
that row is missing. The [English row](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/index.en-US.md#L39) and [declaration](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/interface.ts#L42)
are still present. The hint changed from `type-shape` to `possible-omission`.
For an omission, the [current line](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/index.zh-CN.md#L34) points to the table header
where the missing field should be checked.

The Action summary shows up to three such changes. PropParity requires
one single-page finding on each side, the same affected page, page pair,
matched section, declaration, field and source file. Both occurrences
still count. A missing note does not prove a fix. These are local
replays of historical commits.
