# 三种语言写得一样，默认值还是可能有误

[English](vue.md) · [匹配规则](matching.md#cell-checks) · [Action 指南](ci.zh-CN.md)

## 先试自带示例

准备 Python 3.10+ 和 Node.js 22.13+，在源码包解压目录执行下面一行，无需联网或安装依赖。

```sh
python -I -B -S scripts/check.py examples/fixtures/vue
```

中、英、法三份表格都说每页显示 20 条。[Pager.vue](../examples/fixtures/vue/pager/Pager.vue) 用 `withDefaults` 声明的是 `50`。另一个字段 `showTotal` 在三种语言里都与源码一致。

| 核对项 | 预期 |
| --- | --- |
| 已关联表格 | 2 对，共 2 对 |
| 默认值检查 | 两个字段，每对表格有两种语言，共 8 次 |
| `--json` 中的原始记录 | 4 条 `pageSize` 提示 |
| 需要复查的位置 | [en.md](../examples/fixtures/vue/pager/en.md)、[zh.md](../examples/fixtures/vue/pager/zh.md)、[fr.md](../examples/fixtures/vue/pager/fr.md) 的第 7 行 |
| 默认值来源 | `pager/Pager.vue:8` |

英文分别和中文、法文配对。两次检查指向同一行英文，因此终端只显示 3 行。复制这份示例，把三张表里的 `20` 都改为 `50` 后再运行一次，4 条提示都会消失，8 次检查仍然保留。删除译文也可能让提示消失，同时会减少检查覆盖。

## 该改源码，还是该改文档？

先看单位、未传参时的真实行为，以及显式传参是否会被覆盖。下面两例需要做的判断不同。

- **Inspira UI** 的[英文表](https://github.com/unovue/inspira-ui/blob/cc384ec9d240bbbadb6b8e7375d20d3657f071a7/content/en/2.components/special-effects/border-beam.md#L18)写的是 `15`，[BorderBeam.vue](https://github.com/unovue/inspira-ui/blob/cc384ec9d240bbbadb6b8e7375d20d3657f071a7/app/components/inspira/ui/border-beam/BorderBeam.vue#L18) 的默认值是 `15000`，随后拼上秒单位。浏览器实测默认周期为 15000 秒。[#298](https://github.com/unovue/inspira-ui/pull/298) 只改源码一行，周期变成 15 秒。显式传入 `12`、`1.25` 和 `0` 时都保持原行为。
- **NutUI** 的 [Watermark 参数表](https://github.com/jd-opensource/nutui/blob/844226113aeda4312edd6786c04b90eed54566f9/src/packages/__VUE/watermark/doc.en-US.md#L44)写的是 `16`，[组件声明](https://github.com/jd-opensource/nutui/blob/844226113aeda4312edd6786c04b90eed54566f9/src/packages/__VUE/watermark/watermark.vue#L49)和 `@nutui/nutui` 4.3.16 发布包都使用 `14`。核对文档时还要区分平台。H5 中英文表格的比对结果无法代替 Taro 端核实。

## 复现只改源码的效果

给示例预留一个同级新目录。下面只有 `git fetch` 需要联网。浅克隆也请使用完整的两个提交号。命令只读 Git 对象，不检出项目文件，也不执行项目代码。

```sh
git init -q ../pp-beam
git -C ../pp-beam fetch --no-tags --depth=1 https://github.com/unovue/inspira-ui.git cc384ec9d240bbbadb6b8e7375d20d3657f071a7 2dca13632076dcd57dd798df43ebf07630286b8d
python -I -B -S scripts/check.py ../pp-beam --base-sha cc384ec9d240bbbadb6b8e7375d20d3657f071a7 --head-sha 2dca13632076dcd57dd798df43ebf07630286b8d
```

预期新增 0 条、已有 8 条、消失 4 条。把最后一行的两个提交号互换，会看到 4 条新增提示，涉及 3 个不同的文档行。两个版本均关联到 344 对表格中的 293 对，其余 51 对仍需人工核对。这是本地复验记录，无法据此判断上游维护者是否试用或接入。

## 两个版本在同一批项目上的表现

[24 个仓库的固定快照](snapshots-0.7.csv)用于开发期回归。上面的 Inspira UI 是独立案例，未计入下表。

| 检查项 | 0.6.0 | 0.7.0 |
| --- | ---: | ---: |
| 4,104 对表中关联到源码的数量 | 2,441 | 2,451 |
| 匹配到的字段 | 23,439 | 23,495 |
| 默认值检查 | 601 | 826 |
| 类型检查 | 8,998 | 9,068 |
| 按表格对计数的提示 | 101 | 99 |
| 解析错误 | 4 | 4 |

[全部 22 条差异](changes-0.7.csv)都附有文档和源码行号。新增的 225 次默认值检查都来自 NutUI，5 个字段各有两个语言版本与声明不一致。其余项目没有新增默认值提示。这些数字不能用于估算误报率或用户实际遇到的问题数。

旧版的 12 条提示里，9 条建议使用已弃用名称，2 条把作用不同的 API 视为拼写差异。新版把这 11 条保留在 `unverified` 里供人工复核。另一条来自 antdv-next 的 FormItem，改进表格与声明的关联后，能在正确的子组件中找到 `required`。
