# When three translations agree on the wrong default

[简体中文](vue.zh-CN.md) · [Matching rules](matching.md#cell-checks) · [Action guide](ci.md)

## Try the included example

From the extracted source folder, with Python 3.10+ and Node.js 22.13+, run

```sh
python -I -B -S scripts/check.py examples/fixtures/vue
```

The English, Chinese and French rows all promise 20 items per page.
[Pager.vue](../examples/fixtures/vue/pager/Pager.vue) supplies `50` through
`withDefaults`. The value of `showTotal` agrees on all three pages.

| What to check | Expected |
| --- | --- |
| Linked tables | 2 of 2 pairs |
| Literal comparisons | 8 across two fields and four page occurrences |
| Raw hints in `--json` | 4 for `pageSize` |
| Locations to review | Line 7 of [en.md](../examples/fixtures/vue/pager/en.md), [zh.md](../examples/fixtures/vue/pager/zh.md) and [fr.md](../examples/fixtures/vue/pager/fr.md) |
| Source of the default | `pager/Pager.vue:8` |

English is paired once with Chinese and once with French. Both checks point
to the same English row, so only three lines are shown. In a copy of the
example, change `20` to `50` in all three tables and repeat the command.
All eight checks still run and the four hints disappear. Removing a page
would reduce coverage.

## Decide which side to change

A mismatch identifies a question. Check the unit, the behavior when a prop is
omitted, and explicit overrides. Two fixed examples illustrate the distinction.

- **Inspira UI.** The [English table](https://github.com/unovue/inspira-ui/blob/cc384ec9d240bbbadb6b8e7375d20d3657f071a7/content/en/2.components/special-effects/border-beam.md#L18)
  gives `duration` as `15`. [BorderBeam.vue](https://github.com/unovue/inspira-ui/blob/cc384ec9d240bbbadb6b8e7375d20d3657f071a7/app/components/inspira/ui/border-beam/BorderBeam.vue#L18)
  supplies `15000` and adds the seconds unit. In a browser check the default
  cycle was 15,000 seconds. With the one-line change in [#298](https://github.com/unovue/inspira-ui/pull/298)
  it was 15 seconds. The explicit values `12`, `1.25` and `0` stayed the same.
- **NutUI.** The [Watermark table](https://github.com/jd-opensource/nutui/blob/844226113aeda4312edd6786c04b90eed54566f9/src/packages/__VUE/watermark/doc.en-US.md#L44)
  lists `16`. The [component](https://github.com/jd-opensource/nutui/blob/844226113aeda4312edd6786c04b90eed54566f9/src/packages/__VUE/watermark/watermark.vue#L49)
  and the distributed H5 component in `@nutui/nutui` 4.3.16 default to `14`.
  Check the documentation for the intended platform. A match between
  localized H5 pages cannot confirm a Taro value.

## Replay a source-only change

Reserve a new sibling directory. Only `git fetch` needs the network. Use
both full IDs even in a shallow clone. These commands read the Git objects
without checking out the project or executing its code.

```sh
git init -q ../pp-beam
git -C ../pp-beam fetch --no-tags --depth=1 https://github.com/unovue/inspira-ui.git cc384ec9d240bbbadb6b8e7375d20d3657f071a7 2dca13632076dcd57dd798df43ebf07630286b8d
python -I -B -S scripts/check.py ../pp-beam --base-sha cc384ec9d240bbbadb6b8e7375d20d3657f071a7 --head-sha 2dca13632076dcd57dd798df43ebf07630286b8d
```

Expect 0 new, 8 existing and 4 dropped. Reverse the two IDs in the last
command to see four new hints on three distinct lines. Both revisions
link 293 of 344 table pairs. The other 51 pairs remain unchecked.
These observations come from local replays. They do not measure adoption
or establish that a maintainer ran the tool.
