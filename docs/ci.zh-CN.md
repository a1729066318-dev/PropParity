# GitHub Action 接入指南

[English](ci.md) · [Action 定义](../action.yml) · [六次 PR 回放](replays.md)

在同一个目录下准备组件源码和两种以上语言的 Markdown 或 MDX 参数表。建议使用独立的 `ubuntu-24.04` 任务，授予 `contents: read` 即可。使用运行器自带的 Python、Node 和 Git，无需安装项目依赖、提供模型密钥或授予评论权限。

## 先手动试一次

将[手动运行示例](try-action.yml)放进默认分支的 `.github/workflows/`，在仓库的 **Actions → Try PropParity → Run workflow** 手动运行。先看摘要中关联了多少对表格，再点开文档与源码链接核对提示。手动示例检查整个目录，只展示前 5 条文件标注，不会给 PR 留言。

## 只提示 PR 新引入的问题

将[完整工作流](pull-request.yml)保存为 `.github/workflows/propparity.yml`。使用普通 `pull_request` 事件和默认的合并预览。正式接入建议固定经审核的完整提交 SHA，见[发行说明](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.6.0)。

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
  with:
    fetch-depth: 2
    persist-credentials: false
- id: parity
  uses: a1729066318-dev/PropParity@v0.6.0
  with:
    base-sha: ${{ github.event.pull_request.base.sha }}
    fail-on: never
    max-annotations: '10'
```

默认合并预览的父提交包含对照版本，`fetch-depth: 2` 可以将它一并取回。自定义检出版本时请确认基线提交已在本地。Action 直接读取 Git 对象，不切换分支，不主动拉取历史。基线缺失时会报错。稀疏检出和本地修改可能改变结果。摘要链接使用本次工作流所属的仓库和提交。

| 参数 | 默认值 | 用途 |
| --- | --- | --- |
| `path` | `.` | 工作区内同时包含文档和源码的相对目录 |
| `base-sha` | 空 | 本地已有的 40 位提交 SHA。留空时报告整个目录 |
| `fail-on` | `never` | 默认仅提示。`conflicts` 拦截字段名和回调顺序冲突。`findings` 拦截所有复查提示 |
| `max-annotations` | `10` | 文件标注上限，取值 0 到 50。优先标冲突，不影响统计和拦截规则 |

两次扫描使用同一版本的检查器。仅改源码也可能触发提示。比较时忽略行号变化，按页面、需核对的一侧、声明、源文件、类别、字段与观测值配对。重复出现时逐个抵消。重命名文件或首次匹配到原有表格也可能产生新增提示。

同一页面的多张表关联到同一个声明时，优先使用两个版本中都唯一且不变的双语标题组合。若无法区分，再核对其余已关联字段。去掉待复查字段后，两边的字段集合须完全相同、各自唯一，且至少含两个字段。证据不足时仍按相同提示的次数配对，可能漏掉一处修好、另一处新出现相同问题的情况。

## 在本地核对同一个 PR

在源码包中运行 `python -I -B -S scripts/check.py`，或通过 wheel 安装 `propparity`。默认扫描当前文件，指定 `--base-sha` 后仅输出新提示并据此决定退出码。还可以用 `--head-sha` 指定第二个本地提交。详见[固定提交对照、退出码和覆盖说明](pilot.zh-CN.md)。

## 如何读结果

- `findings` 和 `conflicts` 分别统计复查提示与其中的冲突。有基线时只统计新增项。
- `existing` 是两边共有的提示数。`dropped` 表示基线中有、这次没有的提示数。删除文档或失去匹配也会使提示消失。全量扫描时这两项均为零。
- `linked-tables` 与 `matched-fields` 分别统计本次关联的表格对数和字段数。关联表格减少时额外警告。
- `coverage` 为 `uncovered` 时没有表格关联到源码，严格模式会失败。`partial` 表示至少关联一对表格，但本次或基线存在跳过文件或解析失败。`linked` 表示存在关联且未记录上述问题，仍需查看未匹配表格数量。
- 摘要最多列出 20 条提示。一个共同拼写问题可能标注两份文档。GitHub 也可能限制实际展示数量。

覆盖不完整时，警告会分别列出当前版本和基线中解析失败、跳过的文件数。任务摘要为每个版本的每类问题最多列出三个路径示例，警告本身不包含路径。

无效配置、路径不存在、基线缺失和运行错误会使任务失败。使用其他运行环境时需要 Python 3.10 以上、Node.js 22.13 以上和 Git。独立命令行工具无覆盖时仍返回 2。详见[安全说明](../SECURITY.md)。
