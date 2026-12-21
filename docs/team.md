# 团队协作

**中文** | [English](./team_en.md) | [日本語](./team_ja.md) | [Русский](./team_ru.md)

<a id="worktrees"></a>

## 并行开发与评审

同一任务开始新一轮时增加 `--attempt`。接手人用 `--owner` 和 `--event claim`、`delegate` 或 `takeover` 登记，完成时沿用轮次和负责人，去掉事件。低轮次的迟到结果只留作历史。所有参与者都应先升级工具包，再开始使用编号。

用 `--result pending` 配合 `needs_input`、`needs_approval`、`paused` 或 `interrupted` 记录待办。`board` 会列出需要人处理的事项。评审失败可用 `--return-to` 指定依赖链上的任务。修正后由评审人复核，其他分支的结果保留。`--review-file` 必须列在 `--file` 中，行号从 1 开始，文件指纹变更后请重新定位。

下面第一条只读。其余命令以导出功能为例，请按实际项目替换文件、检查和结论。工作树路径重叠是核对线索，工具不会合并分支、执行记录中的命令或批准操作。

```sh
python scripts/aios.py worktrees --target ../project --format markdown
python scripts/aios.py handoff --target ../project --task EXPORT-1-review --attempt 2 --summary "Filter missing" --check "Downloaded CSV matches the filtered list" --result failed --return-to EXPORT-1-api --file api/export.py --file web/export.tsx --review-file api/export.py --line 1
python scripts/aios.py board --target ../project --plan examples/board.json --format markdown
```
