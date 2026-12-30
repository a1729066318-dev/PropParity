# 这条提示是本次改动引入的吗？

[English](coverage.md) · [正反向数据](coverage.csv) · [Action 接入](ci.zh-CN.md)

任选一例。在本地已有两个提交的仓库根目录运行对应命令。将 [0.7.0 源码包](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/PropParity-0.7.0-source.zip)解压到仓库的同级目录。需要 Python 3.10+、Node.js 22.13+ 和 Git。无需安装项目依赖、切换分支或改动 CI。

## Varlet · 不同字段用了同一个名字

在 [Varlet](https://github.com/varletjs/varlet) 根目录运行

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py packages/varlet-ui/src/uploader --base-sha b991f6f0329c12cc21042174f275e6ac5396b674 --head-sha c5daa19b1e6b8699c60438f11ef76b13258a0704
```

预期新增 1 条 `repeated-name`，已有 0 条，关联 1/2 对表。[英文表](https://github.com/varletjs/varlet/blob/c5daa19b1e6b8699c60438f11ef76b13258a0704/packages/varlet-ui/src/uploader/docs/en-US.md#L368-L369)把上传状态和数值进度都写成了 `state`。[声明](https://github.com/varletjs/varlet/blob/c5daa19b1e6b8699c60438f11ef76b13258a0704/packages/varlet-ui/src/uploader/props.ts#L10)中，进度对应 `progress`。这组表在上个版本就能关联到源码。

## G6 · 翻译让旧问题第一次被发现

在 [G6](https://github.com/antvis/G6) 根目录运行

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py packages --base-sha d0092b1778318315f480fafaeb55f03bf6bb5ae0 --head-sha 282d0b2bc235fb7e11a0750da847d695c2590935
```

预期新增 1 条 `shared-spelling-hint`，已有 2 条，关联 46/137 对表。[#7103](https://github.com/antvis/G6/pull/7103) 之前，[中文行](https://github.com/antvis/G6/blob/d0092b1778318315f480fafaeb55f03bf6bb5ae0/packages/site/docs/manual/element/edge/build-in/Quadratic.zh.md#L25)已经用了复数 `controlPoints`，[英文标题](https://github.com/antvis/G6/blob/d0092b1778318315f480fafaeb55f03bf6bb5ae0/packages/site/docs/manual/element/edge/build-in/Quadratic.en.md#L11)还是单数。后来[英文表格](https://github.com/antvis/G6/blob/282d0b2bc235fb7e11a0750da847d695c2590935/packages/site/docs/manual/element/edge/build-in/Quadratic.en.md#L25)也写成了复数，两张表这时才可比。[源码](https://github.com/antvis/G6/blob/282d0b2bc235fb7e11a0750da847d695c2590935/packages/g6/src/elements/edges/quadratic.ts#L20)读取的是单个 `controlPoint`。

## 反过来检查

把两个提交号互换，在末尾加上 `--json`。前两个例子的 `comparison.dropped` 都等于 1。只有 G6 的 `comparison.no_longer_linked` 等于 1。原来的页面对和声明失去了关联，单凭提示消失无法确认问题已修复。

以上均为选定公开提交的本地回放。不能据此认定上游项目已使用本工具。

## Ant Design X · 同一个字段换了一种提示

在仓库根目录比较 [#1818](https://github.com/ant-design/x/pull/1818) 合入前的基线和合入提交。查看详细报告末尾的字段变化。

```sh
python -I -B -S ../PropParity-0.7.0/scripts/check.py . --base-sha 8bc7a8d8255df78be8db3a0feeb30f3e8c6d3d80 --head-sha 977e5fcc0dd7b56e100f81a30fec24c0817d98bc --verbose
```

两个方向都是 1 条新增、1 条既有、1 条消失。[原中文表](https://github.com/ant-design/x/blob/8bc7a8d8255df78be8db3a0feeb30f3e8c6d3d80/packages/x/components/code-highlighter/index.zh-CN.md#L40)把 `classNames` 写成了 `string`。合入后这一行消失，[英文行](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/index.en-US.md#L39)和[声明](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/interface.ts#L42)仍在。提示从 `type-shape` 变成了 `possible-omission`。新版的[定位行](https://github.com/ant-design/x/blob/977e5fcc0dd7b56e100f81a30fec24c0817d98bc/packages/x/components/code-highlighter/index.zh-CN.md#L34)指向需要复核的中文表头。

Action 摘要最多列出三项。只有两侧各有一条指向单份文档的提示，复查页面、文档对、匹配到的表格章节、声明、字段和源码路径都对应时，才会给出说明。两条提示仍分别计数。没有说明也不能证明已修复。以上为历史提交的本地回放。
