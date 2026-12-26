# Two missing props in the English ProCard API

A developer reading the English table could see how to collapse a card but
could not find how to mark it as selected. The Chinese table documented
`checked` and `onChecked`. Both were already in the component's TypeScript
declarations.

[Ant Design Pro Components PR #9846](https://github.com/ant-design/pro-components/pull/9846)
was merged into `master` on December 26, 2026. The
[patch](https://github.com/ant-design/pro-components/commit/368a31ceed4cb6a38695623661ca259281381687)
adds two English rows. No component code changed.

| What to verify | Evidence |
| --- | --- |
| The translation gap | [Chinese rows](https://github.com/ant-design/pro-components/blob/9e75c607d1ad95011a7eab7a774d106ba2634906/site/zh-CN/components/card.mdx#L304-L305) · [English table before the fix](https://github.com/ant-design/pro-components/blob/9e75c607d1ad95011a7eab7a774d106ba2634906/site/en-US/components/card.mdx#L289-L320) |
| The public prop types | [`checked` and `onChecked` declarations](https://github.com/ant-design/pro-components/blob/9e75c607d1ad95011a7eab7a774d106ba2634906/src/card/typing.ts#L100-L102) |
| Click handling | [The later props spread can override the click handler](https://github.com/ant-design/pro-components/blob/9e75c607d1ad95011a7eab7a774d106ba2634906/src/card/components/Card/index.tsx#L540-L549) |
| The published change | [English rows after the fix](https://github.com/ant-design/pro-components/blob/368a31ceed4cb6a38695623661ca259281381687/site/en-US/components/card.mdx#L319-L320) |

PropParity located the missing rows. Reviewing the implementation clarified
what those rows should say. The caller controls `checked`. When both click
callbacks are supplied, the caller's `onClick` takes precedence.

## Reproduce the comparison

Install [PropParity 0.4.0](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.4.0)
with Python 3.10+ and have Node.js 22.13+ on your PATH. Run the following
in Bash with Git. It uses a fresh temporary directory, fetches the merge
commit and its parent from GitHub, and checks the same four files at both
revisions. No build or package install from Pro Components is needed.

```bash
(
  set -eu
  work=$(mktemp -d)
  cd "$work"
  git init -q
  git remote add origin https://github.com/ant-design/pro-components.git
  fix=368a31ceed4cb6a38695623661ca259281381687
  git fetch -q --no-tags --depth=2 --filter=blob:none origin "$fix"
  for revision in "$fix^" "$fix"; do
    git restore --source="$revision" --worktree -- \
      site/en-US/components/card.mdx site/zh-CN/components/card.mdx \
      src/card/typing.ts src/card/components/Card/index.tsx
    git rev-parse "$revision"
    propparity .
  done
  echo "Files kept in $work"
)
```

| English table review hints | Before `9e75c60` | After `368a31c` |
| --- | --- | --- |
| `checked`, `onChecked` | 2 | 0 |
| `prefixCls`, `ref` | 2 | 2 |

Both scans linked three of six table pairs to source and matched 36 fields.
One table pair was ambiguous and two were unresolved. The two remaining
hints need a separate decision about which props the table should cover.

This case documents an upstream correction found with PropParity. It does
not establish a deployment in the upstream project's CI. For the wider
sample and its limitations, see the [validation notes](validation.md).
