# 不切换分支，核对一次 PR

[English](pilot.md) · [Action 接入](ci.zh-CN.md) · [24 个仓库快照](snapshots.csv) · [逐次比较](comparisons.csv)

维护组件库时，最需要确认的是一次改动带来了哪些新提示。PropParity 0.6 可以把当前目录与某个 Git 提交比较，也可以只读取本地的两个提交。扫描无需安装目标项目的依赖，不会切换分支或暂存文件。

## 检查本地修改

准备 Git、Python 3.10+ 和 Node.js 22.13+。在解压后的 PropParity 目录执行以下命令，把 `../my-library` 换成自己的项目目录。Bash 和 PowerShell 都可以使用。

```sh
python -I -B -S scripts/check.py ../my-library --base-sha "$(git -C ../my-library rev-parse HEAD)"
```

默认检查磁盘上的文件，包含尚未提交的修改和支持格式的未跟踪文件。若要复现 CI，请指定任务实际使用的基线与合并结果 SHA。两个提交都需要在本地，浅克隆可能没有父提交。已安装 wheel 时可将 `python -I -B -S scripts/check.py` 换成 `propparity`。

Windows 上较长的 Git 请求会把对象编号暂存在临时文件中，用完关闭并删除，不写入源码或路径。详见[运行说明](../SECURITY.md)。

## 复现一次真实修复

[ProCard #9846](https://github.com/ant-design/pro-components/pull/9846) 在英文 API 表补上了 `checked` 和 `onChecked`。请为例子在 PropParity 旁边预留新的空目录。下列示例中只有 `git fetch` 需要联网，用于下载公开提交。整个过程不检出项目文件，也不执行项目代码。

```sh
git init -q ../pp-procard
git -C ../pp-procard fetch --no-tags --depth=1 https://github.com/ant-design/pro-components.git 9e75c607d1ad95011a7eab7a774d106ba2634906 368a31ceed4cb6a38695623661ca259281381687
python -I -B -S scripts/check.py ../pp-procard --base-sha 9e75c607d1ad95011a7eab7a774d106ba2634906 --head-sha 368a31ceed4cb6a38695623661ca259281381687 --fail-on-findings
```

预期结果为 **0 条新增、4 条已有、2 条消失**，退出码 0。把两个 SHA 对调后，可以重新检出两个缺失字段，退出码为 1。两个方向都关联到 43 对表和 404 个字段。

## 为什么要选对父提交

[X Vue #536](https://github.com/wzc520pyfm/ant-design-x-vue/pull/536) 的合并结果中，[中文 Sender 表](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/docs/component/sender.md#L210)和[类型声明](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/packages/components/sender/interface.ts#L148)都有 `autofocus`，[英文表](https://github.com/wzc520pyfm/ant-design-x-vue/blob/65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee/docs/en/component/sender.md#L195)缺少这一行。分别以两个父提交为基线，对同一个合并结果做检查。

```sh
git init -q ../pp-sender
git -C ../pp-sender fetch --no-tags --depth=2 https://github.com/wzc520pyfm/ant-design-x-vue.git 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
python -I -B -S scripts/check.py ../pp-sender --base-sha a95ce251e952006d1efbd85adf3e6b03a6231429 --head-sha 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
python -I -B -S scripts/check.py ../pp-sender --base-sha b7cb6347474c346e929652b0979403cf5f469ea5 --head-sha 65f128a2bf3b7ad7a3e950e95c3ca4db0f8539ee
```

| 基线 | 基线已关联表对 | 新增 | 已有 | 消失 |
| --- | ---: | ---: | ---: | ---: |
| 第一父提交，main | 0 | 1 | 0 | 0 |
| 第二父提交，dev | 65 | 0 | 1 | 0 |

合并结果共 96 对表，其中 65 对能关联到源码，匹配到 429 个字段。第一父提交中还没有相应的英文页，第二父提交中已存在这处遗漏。合并后，主分支首次具备了比对条件。仅凭“新增”二字无法判断遗漏由谁造成。

## 读懂输出

- `--json` 保留当前版本的表格清单和覆盖情况。传入 `--base-sha` 时，`pages[].tables[].findings`、`summary.finding_types` 和 `summary.pairs_with_findings` 只计新增提示。`comparison` 单独记录 `base_sha`、`head_sha`、`new`、`existing`、`dropped` 和 `base_summary`。对比工作目录时，`head_sha` 为 null。不传基线时，沿用完整扫描格式。
- `--github` 只为新提示生成标注。请确保被扫描的版本与 PR 展示的版本一致。即使没有新提示，也要检查文件跳过、解析失败、关联表减少或基线没有覆盖等警告。
- 命令行默认在当前版本有可核对的表时返回 0。新增提示触发所选策略时返回 1。参数无效、执行出错或当前版本没有关联表时返回 2。`--fail-on-conflicts` 检查字段名、重复占位和回调顺序冲突。`--fail-on-findings` 包含建议复查的项目。[Action](ci.zh-CN.md) 默认仅提示。

## 数据范围

[快照数据](snapshots.csv)来自 24 个固定公开版本，在相同的选定源码和 Markdown 文件上分别本地运行 0.5.0 与 0.6.0。字段按关联表对计数。同一字段可能在多张表或多个语言组合中出现。样本选择、文件格式和未关联的表都会影响结果。

24 个仓库中共有 4,104 对表，其中 2,441 对能关联到源码，匹配到 23,439 个字段。RSuite 增加了 134 次类型检查和 7 次默认值检查。G6 消除了两条 `Required` 标记导致的误报。全部样本的提示数从 103 降至 101。NG-ZORRO 仍有 4 个文件在两个版本中都未能解析。

[提交对照](comparisons.csv)分别记录已知修复、反向检查、X Vue 的两个父提交和事先选定的 40 个已合并改动。对于 ProComponents、RSuite、Ant Design X、Varlet，各从冻结的 60 个近期更新的已合并 PR 中，按合并时间从新到旧选 10 个。选样时未读取扫描结果。作者须为 GitHub User 类型，目标为默认分支，改动 1 到 100 个路径，可以取得合并提交和第一父提交，且至少覆盖下表中的一个路径。排除我们提交的修复。

| 项目 | 选样路径前缀 |
| --- | --- |
| ProComponents | `site/en-US/components/`、`site/zh-CN/components/`、`src/` |
| RSuite | `docs/pages/components/`、`src/` |
| Ant Design X | `packages/x/components/` |
| Varlet | `packages/varlet-ui/src/` |

40 个预选合并均未产生新增提示，其中 7 次仅部分覆盖，原因是较早的 RSuite 版本有 16 个文件未能解析。另测的 6 次已知修复共消除 11 条提示，交换前后提交后 11 条都能再次检出。上面的 X Vue 对照单独计数。

路径筛选只用于选样，实际扫描两棵完整提交树内符合规则的文件。[早期修复记录](replays.md)里列有 GitHub 生成的合并预览，可能被重建或清除。这里的计数仅描述本地运行结果，不能推算通用误报率、召回率或第三方使用情况。
