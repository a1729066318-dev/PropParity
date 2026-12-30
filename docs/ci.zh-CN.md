# GitHub Action 接入指南

[English](ci.md) · [Action 定义](../action.yml) · [六次 PR 回放](replays.md)

在同一个目录下准备组件源码和两种以上语言的 Markdown 或 MDX 参数表。建议使用独立的 `ubuntu-24.04` 任务，授予 `contents: read` 即可。使用运行器自带的 Python、Node 和 Git，无需安装项目依赖、提供模型密钥或授予评论权限。

## 先手动试一次

将[手动运行示例](try-action.yml)放进默认分支的 `.github/workflows/`，在仓库的 **Actions → Try PropParity → Run workflow** 手动运行。先看摘要中关联了多少对表格，再点开文档与源码链接核对提示。手动示例检查整个目录，只展示前 5 条文件标注，不会给 PR 留言。

## 只提示 PR 新引入的问题

将[完整工作流](pull-request.yml)保存为 `.github/workflows/propparity.yml`。使用普通 `pull_request` 事件和默认的合并预览。正式接入建议固定经审核的完整提交 SHA，见[发行说明](https://github.com/a1729066318-dev/PropParity/releases/tag/v0.7.0)。

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
  with:
    fetch-depth: 2
    persist-credentials: false
- id: parity
  uses: a1729066318-dev/PropParity@v0.7.0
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

发行版的独立试用示例在任务级设置 `continue-on-error: true`。请点开步骤查看错误。要让失败策略生效，请先移除这一行。可从发行版下载[固定完整提交 SHA 的只读示例](https://github.com/a1729066318-dev/PropParity/releases/download/v0.7.0/propparity-advisory.yml)，参阅 [GitHub 对第三方 Action 的建议](https://docs.github.com/en/actions/reference/security/secure-use#using-third-party-actions)。

## 如何读结果

- `findings` 和 `conflicts` 分别统计复查提示与其中的冲突。有基线时只统计新增项。
- `existing` 是两边共有的提示数。`dropped` 表示基线中有、这次没有的提示数。删除文档或失去匹配也会使提示消失。全量扫描时这两项均为零。
- `linked-tables` 与 `matched-fields` 分别统计本次关联的表格对数和字段数。关联表格减少时额外警告。
- `coverage` 为 `uncovered` 时没有表格关联到源码，严格模式会失败。`partial` 表示至少关联一对表格，但本次或基线存在跳过文件或解析失败。`linked` 表示存在关联且未记录上述问题，仍需查看未匹配表格数量。
- 摘要最多列出 20 条提示。一个共同拼写问题可能标注两份文档。GitHub 也可能限制实际展示数量。

### 多语言重复检查

JSON、Action 输出和退出策略仍按表格对计数。同一英文页分别与两种语言配对时，英文单元格可能出现两次。命令行、行内标注和任务摘要对默认值、类型形态与回调顺序的重复检查合并展示。只有文档位置、字段、源码位置、文档值和声明值均相同才合并。合并后只占一个预览和标注位置。

若检出到子目录，`path` 应包含该目录，例如 `lib/packages`。每次选一个仓库。文件链接以当前工作流所属的仓库和提交为准。指定 `base-sha` 时，扫描目录应位于工作区内的 Git 检出中。

### 稀疏检出

Action 扫描磁盘上的文件。在 Git 工作区内，如果扫描目录下有符合筛选条件、被标为 [skip-worktree](https://git-scm.com/docs/git-ls-files) 且未实际检出的文件，工具会将它们计入跳过数。仍有关联时显示 `partial`，无关联时显示 `uncovered`。默认 `never` 模式会给出警告，严格模式以 2 退出。请检出目标目录中的完整文档和源码。被过滤的文件、目录外的路径和普通删除不会触发此检查。如果本地具备两个提交对象，也可以给 CLI 的 `--base-sha` 和 `--head-sha` 分别传入完整提交 ID，直接从 Git 读取。

即使关联的表格总数不变，也可能有旧页面退出、新页面加入。工具按两份文档的路径、声明文件和声明名判断关联是否存在，忽略页面先后、行号与标题。同一组页面里若有多个表格共用一个声明，仍可能漏掉其中某个表格的变化。

指定基线后，`--json` 的 `comparison.newly_linked` 统计新增提示中，基线没有对应关联的条数。`comparison.no_longer_linked` 统计消失提示中，本次没有对应关联的条数。两项都已计入原有总数。移动页面或给声明改名也会影响它们。任务摘要最多列出三对受影响的旧页面。[用真实提交试跑](coverage.zh-CN.md)。

消失提示和新增提示可能指向同一个字段。如果提示类别变化、两侧匹配都唯一，摘要最多列出三项，并给出旧行号和当前行号。给 `--base-sha` 加上 `--verbose` 可看全部变化。计数、标注和退出码保持原有规则。可在[历史提交示例](coverage.zh-CN.md)中复验 Ant Design X 的 `classNames`。

覆盖不完整时，警告会分别列出当前版本和基线中解析失败、跳过的文件数。任务摘要为每个版本的每类问题最多列出三个路径示例，警告本身不包含路径。

无效配置、路径不存在、基线缺失和运行错误会使任务失败。使用其他运行环境时需要 Python 3.10 以上、Node.js 22.13 以上和 Git。独立命令行工具无覆盖时仍返回 2。详见[安全说明](../SECURITY.md)。
