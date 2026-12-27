# What a pull request changes

For a comparison without checking out either revision, see the
[0.6.0 replay guide](pilot.md). The experiments below used 0.5.0.

A repository can have years of differences across its translations. Blocking
a contributor on all of them makes it hard to introduce a new check. These
local replays measure what the [Action](ci.md) would put in scope.

For example, the RSuite change corrected one callback signature. The proposed
revision retained seven unrelated hints. Checking it with `fail-on: findings`
and a base succeeded. Reversing the change flagged **one** line, the
[Chinese Button table](https://github.com/rsuite/rsuite/blob/ca41d20108465059fa5657e0fbffe41fb6cad918/docs/pages/components/button/zh-CN/index.md#L102),
against the [onToggle declaration](https://github.com/rsuite/rsuite/blob/ca41d20108465059fa5657e0fbffe41fb6cad918/src/Button/Button.tsx#L63).

| Change | Base → checked revision | Existing hints hidden | New on forward scan | New on reverse scan |
| --- | --- | ---: | ---: | ---: |
| [ProCard selection](https://github.com/ant-design/pro-components/pull/9846) | `9e75c607d1ad` → `368a31ceed4c` | 4 | 0 | 2 |
| [RSuite Button callback](https://github.com/rsuite/rsuite/pull/5125) | `ca41d2010846` → `c5bb83ff5b21` | 7 | 0 | 1 |
| [Ant Design X classNames](https://github.com/ant-design/x/pull/2117) | `a68136307c78` → `61d83b98d6ea` | 0 | 0 | 2 |
| [Vexip UI UploadList](https://github.com/vexip-ui/vexip-ui/pull/617) | `cb1685acc781` → `6950358cff8e` | 4 | 0 | 1 |
| [Semi Cropper](https://github.com/DouyinFE/semi-design/pull/4141) | `744969a42cb5` → `7255724c34c9` | 24 | 0 | 1 |
| [Semi Chat arrays](https://github.com/DouyinFE/semi-design/pull/4143) | `744969a42cb5` → `c6c6ba0e1928` | 21 | 0 | 4 |

## What was tested

On 2026-12-26 we fetched the ProCard fix on the default branch and five
GitHub PR merge previews with their parents. The merge previews were
temporary refs and can change. Each comparison used the first parent as
its base. For each pair we also compared the checked revision to itself
(zero new findings) and reversed the comparison (the old issue returned).
The same local launcher, inputs and output mappings from `action.yml` ran
against separate checkouts. A strict policy failed on each reversal.

These are selected regression cases from the project's own contributions.
They do not measure precision on unknown changes or show adoption by the
upstream projects. There are five projects and two cases share the same
base. The Semi scans marked coverage partial because four large bundled
files exceeded the per-file limit. One shared spelling hint produces two
annotations. Two incorrect cells in two languages count as four findings.

## Reproduce one comparison locally

In a checkout of PropParity v0.5.0, with Bash, Git, Python 3.10+ and Node
22.13+ available, run the commands below. The script reads the public
ProCard fix in a new temporary directory. It does not run the component
library's build or install dependencies. Remove that directory when done.

```sh
action_root="$PWD"
checkout="$(mktemp -d)"
git -C "$checkout" init -q
git -C "$checkout" fetch --depth=2 --no-tags \
  https://github.com/ant-design/pro-components.git \
  368a31ceed4cb6a38695623661ca259281381687
git -C "$checkout" checkout -q --detach FETCH_HEAD
GITHUB_WORKSPACE="$checkout" \
  PP_BASE=9e75c607d1ad95011a7eab7a774d106ba2634906 \
  PP_FAIL_ON=findings python -I -B -S "$action_root/scripts/run_action.py"
```

Expect `findings=0`, `existing=4` and `dropped=2`. The
[focused ProCard example](procard.md) checks just four files and therefore
has two remaining findings instead of four.
