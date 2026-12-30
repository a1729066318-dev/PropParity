# Validation notes

## 0.7.0 checks

[Try the Vue example](vue.md) or [阅读中文复验说明](vue.zh-CN.md).
The [snapshot comparison](snapshots-0.7.csv) uses the same 24 fixed revisions
as the previous release. Each row gives raw counts for both versions.
The snapshots informed development. Counts describe coverage on these inputs
and cannot establish a false positive rate. A check with no comparable
cells has a count of zero. Inspect the recorded skips and parse errors.

| Across 24 repositories | 0.6.0 | 0.7.0 |
| --- | ---: | ---: |
| Table pairs linked to source out of 4,104 | 2,441 | 2,451 |
| Fields matched | 23,439 | 23,495 |
| Literal default checks | 601 | 826 |
| Type checks | 8,998 | 9,068 |
| Findings in paired tables | 101 | 99 |
| Parse errors | 4 | 4 |

The [22 changed findings](changes-0.7.csv) include direct links to each
document and declaration. All 225 additional default checks came from NutUI.
Five fields differed in two languages each. These ten notices establish
declaration differences. An unused prop, a service wrapper or a different
platform can change what they mean at runtime.

Of the twelve former suggestions, nine pointed to deprecated names and
two involved separate API roles. Both groups remain available in
`unverified`. A FormItem section in antdv-next now links to its own
declaration, where `required` exists. The two fewer findings overall
do not measure the number of user-visible bugs fixed.

### Interpreting coverage changes

[Two historical edits](coverage.md) illustrate how newly comparable tables
affect a diff. The [four rows](coverage.csv) include both directions for
each edit. These are local checks of selected public revisions. They do not
measure adoption or give a repository-wide accuracy estimate.

## 0.6.0 local comparisons

The [replay guide](pilot.md) covers the sampling criteria, a two-parent merge
and a merged repair. [Snapshot results](snapshots.csv) and [paired commit
results](comparisons.csv) record the exact revisions, counts and limitations
of these local tests. They measure scanner behavior. No installation or
endorsement by the projects is implied.

## 0.4.0 cell checks

In ten additional snapshots, PropParity linked 751 table pairs and 7,205 fields.
It compared 190 default cells and 1,635 type cells with source evidence. These
are coverage counts for the selected snapshots. The same field can contribute
one cell per language in each pair. A zero means there was no comparable
evidence for that check.

| Source snapshot | Linked table pairs | Literal defaults checked | Type cells checked | Parse errors |
| --- | ---: | ---: | ---: | ---: |
| [ant-design/ant-design-web3](https://github.com/ant-design/ant-design-web3/tree/dcb9474d82d75931ecf4e469b7c954f59e09dd12) | 37 | 6 | 155 | 0 |
| [antdv-next/antdv-next](https://github.com/antdv-next/antdv-next/tree/b400625bb8a0b9619fb0cb0ae00dd9f59c75ef32) | 116 | 0 | 1102 | 0 |
| [didi/cube-ui](https://github.com/didi/cube-ui/tree/77c342462be8f97c62f37e33abbe4824756bf057) | 19 | 10 | 0 | 0 |
| [vuepress/ecosystem](https://github.com/vuepress/ecosystem/tree/868f8617649978aa6a874bb11c212982b862bbae) | 0 | 0 | 0 | 0 |
| [Tencent/tdesign-miniprogram](https://github.com/Tencent/tdesign-miniprogram/tree/61158f0965cbc0568db78adfdddd7b8bdec8307f) | 212 | 0 | 6 | 0 |
| [Tencent/tdesign-vue](https://github.com/Tencent/tdesign-vue/tree/06e3af6c677d8b972f706b91b6f3746e119f35b8) | 172 | 0 | 0 | 2 |
| [opentiny/tiny-vue](https://github.com/opentiny/tiny-vue/tree/c267b7c66164fcafa9837214f7bf2addf6885526) | 0 | 0 | 0 | 2 |
| [vexip-ui/vexip-ui](https://github.com/vexip-ui/vexip-ui/tree/cb1685acc7818d51bed4785eb264b0f2d3186134) | 105 | 0 | 104 | 0 |
| [DevCloudFE/vue-devui](https://github.com/DevCloudFE/vue-devui/tree/b56cf294098391e9a683de8e1db10e56d3ca85dd) | 32 | 166 | 0 | 0 |
| [ant-design/x](https://github.com/ant-design/x/tree/a68136307c78a5a41ede9c071cdc53bc6ff2fefb) | 58 | 8 | 268 | 0 |

The new checks raised seven default notices and two type notices. Review
each one in context. For example, a component and its service wrapper can
supply different defaults. Two TinyVue scaffolding templates and two TDesign
Vue examples failed to parse. TinyVue and VuePress had no source-linked tables.
We also reran the eleven snapshots below as regression checks.

## Earlier field and callback checks

The December 2026 development corpus used fixed public commits. The first group
informed source routing, the second group informed header parsing and callback
order, and the last two repositories were first scanned after those changes.
The final scanner also handles escaped required-field markers. Results below
include previously seen repositories and measure coverage only.

| Project at revision | Comparable page pairs | Pairs with a source link |
| --- | ---: | ---: |
| [Tencent/tdesign-vue-next](https://github.com/Tencent/tdesign-vue-next/tree/982b59206bf520ca518ef30894990ae9f971e1d8) | 143 | 142 |
| [DouyinFE/semi-design](https://github.com/DouyinFE/semi-design/tree/e87b11535de2bd3b91d671456c322e1739e23e5f) | 81 | 75 |
| [jd-opensource/nutui](https://github.com/jd-opensource/nutui/tree/844226113aeda4312edd6786c04b90eed54566f9) | 85 | 82 |
| [arco-design/arco-design](https://github.com/arco-design/arco-design/tree/f8cc4be8ad838902f14df4ca53892dcaf0343068) | 80 | 73 |
| [alibaba-fusion/next](https://github.com/alibaba-fusion/next/tree/d5582ba6e5a70978bd5b90cb77d9420a333df788) | 62 | 58 |
| [IDuxFE/idux](https://github.com/IDuxFE/idux/tree/7047b9c1d6b640b79252c1aaca6ac4c656873aa2) | 0 | 0 |
| [rsuite/rsuite](https://github.com/rsuite/rsuite/tree/2432f0733988ea3fb6b852ce5141c1420d82f887) | 94 | 76 |
| [3lang3/react-vant](https://github.com/3lang3/react-vant/tree/88c15e718db67ea6e7c64ddc1662eafe9ae40407) | 0 | 0 |
| [Tencent/tdesign-react](https://github.com/Tencent/tdesign-react/tree/2f507f49b51c738063f34ae216852818ded72eb7) | 151 | 139 |
| [ant-design/pro-components](https://github.com/ant-design/pro-components/tree/9e75c607d1ad95011a7eab7a774d106ba2634906) | 22 | 18 |
| [youzan/zent](https://github.com/youzan/zent/tree/0818b7243169f6618b6da372bbbd6cba035acadb) | 65 | 51 |

Of 1,294 localized page pairs, 783 contained comparable tables and 714 had at
least one source link. Among 1,671 paired tables, 1,330 were linked. The four
source parse failures were in scaffolding templates. An uncovered page is not
a successful check. The sample is concentrated in Chinese and English UI libraries.

In a separate controlled test on 77 selected real tables, a one-letter substitution
in one page was flagged 77 times. A matching substitution on both pages was
flagged 73 times. All 77 row swaps preserved the field match without new hints.
The sample required an already matched table with at least four aligned rows and
an eligible long name. These figures cannot estimate real-world recall or precision.

To reproduce a scan, check out the linked commit and run `propparity . --json`
at the repository root. The corpus used ordinary tracked source and doc files,
omitted generated outputs and dependencies, and used the default size threshold.
A different checkout may include additional files. No upstream source tree
is included in this distribution.
