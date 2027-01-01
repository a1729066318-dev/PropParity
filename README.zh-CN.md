# PropParity

[English](README.md) · [下载 v0.7.0](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.7.0) · [匹配规则](docs/matching.md) · [持续集成](docs/ci.zh-CN.md) · [验证记录](docs/validation.md)

把多语言组件文档中的 API 参数表与本地源码交叉核对。即使中英文表里写着相同的错字，也能从类型声明找到线索。所有结果附带文件名和行号，工具不会修改目标项目。

[**直接在浏览器检查组件**](https://a1729066318-dev.github.io/PropParity/?lang=zh) · [复验 RSuite #5125](https://a1729066318-dev.github.io/PropParity/?lang=zh#rsuite-5125)

粘贴公开的 GitHub 仓库或 PR 链接，也可以打开一份源码和两份 Markdown 文档。本地文件只在浏览器里处理。公开链接使用 GitHub 匿名接口，可能遇到限流。

在[已合并的 Button 文档修复](https://github.com/rsuite/rsuite/pull/5125)中，中文表把 `event` 放在了 `active` 前面，英文表和 TypeScript 都将 `active` 放在前面。点击「复验这 3 个文件」可以看到修复后提示消失。网页每次只检查一个组件。核对全仓请用下面的命令。

## 本地试跑

解压[源码包](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/PropParity-0.7.0-source.zip)。使用 Python 3.10+、Node.js 22.13+ 和 Git，在解压目录执行。第一行检查自带示例，第二行比较相邻目录中自己的项目和它最近一次提交，包含尚未提交的修改。

```sh
python -I -B -S scripts/check.py examples
python -I -B -S scripts/check.py ../my-library --base-sha "$(git -C ../my-library rev-parse HEAD)"
```

[三语言 Vue 示例](docs/vue.zh-CN.md)中，三份文档都说每页 20 条，源码实际声明为 50。运行一行离线命令就能看到三处文档行号和声明位置。

指定 `--head-sha` 可以比较两个已有提交，无须切换分支。可先[复现真实 PR](docs/pilot.zh-CN.md)，或查看 [24 个固定版本的对比数据](docs/vue.zh-CN.md#两个版本在同一批项目上的表现)。零条新增提示也可能是尚未关联到源码，请同时看关联表数。

补上翻译后，原有问题可能第一次被发现。移动页面后，原有提示也可能消失。可以[用真实提交复核覆盖变化](docs/coverage.zh-CN.md)。

## 在 GitHub 的 PR 中只看新增问题

将[完整工作流](docs/pull-request.yml)保存为 `.github/workflows/propparity.yml`。
使用 `ubuntu-24.04` 和只读的 `contents: read` 权限，无需安装依赖、配置密钥或授予评论权限。

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
  with:
    fetch-depth: 2
    persist-credentials: false
- uses: a1729066318-dev/PropParity@v0.7.0
  with:
    base-sha: ${{ github.event.pull_request.base.sha }}
```

默认比较 PR 合并预览和目标分支，只标注新增提示。历史问题单独计数，默认不会因提示而失败。
可以先[手动试跑一次](docs/try-action.yml)，再看[接入选项](docs/ci.zh-CN.md)和[六次 PR 回放](docs/replays.md)。

## 已合并的文档修复

ProCard 英文 API 表漏掉了 `checked` 和 `onChecked`。PropParity 从中文表格和 TypeScript 声明里找到了这两个属性。核对组件实现后，我们补充了选中状态的控制方式和点击回调的优先级。[上游已合并这次修复](https://github.com/ant-design/pro-components/pull/9846)。用公开版工具和四份文件即可[复现修复前后的检查结果](docs/procard.md)。

## 单元格检查

支持默认值和类型结构两种复查提示。比如中英文都写宽度为 `40`，Vue 属性声明却是 `default: 36`，工具会分别标出两个文档行号及默认值的声明位置。又如表格写 `Message`，TypeScript 声明为 `Message[]`，工具会标出缺少数组括号的页面。两种语言中只有一份写错时，提示只指向对应的行。

这两种提示默认不阻断构建。具体支持范围见[匹配规则](docs/matching.md#cell-checks)。

## 运行示例

需要 Python 3.10 以上和 Node.js 22.13 以上。Windows 解压源码后双击 `run-windows.cmd`，直接回车即可试用。也可以把包含文档和源码的本地项目目录拖到该文件上。

在源码目录执行以下命令可以安装命令行工具。

```sh
python -m pip install .
propparity examples
```

也可以将预构建的 wheel 放在当前目录后离线安装。

```sh
python -m pip install --no-index ./propparity-0.7.0-py3-none-any.whl
python -m propparity --version
```

从源码构建时需要 Hatchling。扫描时无需联网、模型密钥或目标项目的依赖。示例文件特意保留三条线索，包括英中共同拼错、中文回调参数顺序不同、英日字段名不一致。

## 检查自己的仓库

```sh
propparity ./my-library --verbose
propparity ./my-library --json > report.json
propparity ./my-library --github
```

源码和 Markdown 或 MDX 文档须在同一个扫描根目录内。表格第一列应为字段名。通过名称、表格标题、组件路径和字段交集定位声明。复杂类型、动态生成的页面、跨包重导出和不同平台分支可能漏读。

| 结果 | 建议操作 |
| --- | --- |
| `different-name`、`repeated-name` | 对照另一语言的同一行，核对拼写或重复占位 |
| `callback-order` | 对照声明与实际调用，核对具名参数的顺序 |
| `default-value` | 对照明确声明的布尔或十进制默认值，检查组件和服务等入口是否有独立覆盖 |
| `type-shape` | 核对单值与数组、基本类型与键值映射的差异 |
| `shared-spelling-hint` | 两份表采用相同写法，先排除命名映射和别名 |
| `possible-omission` | 检查另一表是否应补行，先排除其他章节和版本差异 |
| `ambiguous`、`unresolved` | 当前无法可靠定位，页面仍待人工检查 |

默认退出码 0 代表至少有一对表定位到了源码。`--fail-on-conflicts` 仅在名称差异、重复占位或回调顺序冲突时返回 1。`--fail-on-findings` 对任何提示返回 1。没有定位到表或命令失败时返回 2。先使用提示模式，核查项目内误报后再考虑阻断合并。

项目自身采用 [MIT](LICENSE)，所附 TypeScript 解析器保留[上游许可](THIRD_PARTY_NOTICES.md)。
