# Validation notes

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
