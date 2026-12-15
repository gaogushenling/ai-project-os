# 检查上下文与维护记忆

**中文** | [English](./maintenance_en.md) | [日本語](./maintenance_ja.md) | [Русский](./maintenance_ru.md) · [入门指南](./getting-started.md)

从工具包根目录运行下列命令，使用 Python 3.11 及以上版本。把 `PROJECT` 换成协作层根目录。两份报告均可离线生成。任务描述和编号里不要包含敏感信息。

## 检查任务预计加载的文件

```sh
python scripts/aios.py context --target PROJECT --task "继续处理 APP-1 并部署" --format json
python scripts/aios.py context --target PROJECT --route resume --route verify --format json
```

使用默认模板时，第一条命令会选中 `resume` 和 `operate`。执行前检查 `requires_confirmation`。第二条命令显式合并续办和验证门禁。用 `python scripts/aios.py resume --target PROJECT --task APP-1` 另查最近交接。旧日志里的指令不能提供本次授权。

脚本读取 `docs/ai/routes.json`。英文信号按完整单词匹配，不区分大小写。中文信号按子串匹配。带工单号的“继续”请求也能命中已有的续办路由。有门禁的动作优先于笼统描述，匹配到的确认要求始终保留，续办时也保留实际动作的门禁。无匹配时使用 `default`。关键词匹配可能误判，有歧义时请核对意图，重复指定 `--route` 可列出本次全部适用动作。报告未列门禁时，仍须遵守项目现行授权规则。

报告覆盖项目入口、项目记忆技能、路由、项目索引与选中的文件。按解析后的路径去重，拒绝缺失文件和根目录外路径。大小来自文件系统元数据，不输出文件正文或任务原文。`estimated_tokens` 按总字节数除以 4 后向上取整，精度受语言、编码和分词器影响。`telemetry` 为空。脚本未测量实际读取、对话历史、工具、缓存、实际令牌用量、费用或节省量。

## 复核生效中的记忆

```sh
python scripts/aios.py memory --target PROJECT --format json
python scripts/aios.py memory --target PROJECT --task "构建项目" --as-of 2026-01-15 --format json
```

报告检查 `docs/ai/memory.json` 中的工具失败、纠偏和回归记录，只列编号和建议，不输出证据或解决方案正文。

- `expired` 列出截止日期早于复核日的记录，默认按今天计算。指定日期只改变到期比较，历史复盘要使用对应的历史版本。
- 提供任务时，`relevant` 列出触发词匹配且未过期的记录。另查 `without_triggers` 中没有触发词的记录。证据所依赖的输入有变化时需重新验证。
- `duplicates` 按相同的触发词集合和处理方案分组，忽略空白差异和触发词大小写。`conflicts` 标记触发词重合但方案不同的组。不同规则可能共用触发词，采纳建议前应核对适用范围、负责人、日期和原始证据。
- `merge_suggestions` 供人工复核。修改保留的条目时，保留所有适用约束和证据引用。先解决 `duplicate_ids` 的编号歧义再移动记录。脚本不会自动合并或清理。

## 按一个编号归档或恢复

将 `example-id` 换成报告中的准确编号。先预演并核实原始证据，只应用确定要做的修改。操作后检查 Git 差异并验证项目。

```sh
python scripts/aios.py memory --target PROJECT --archive example-id
python scripts/aios.py memory --target PROJECT --archive example-id --apply
python scripts/aios.py validate --target PROJECT
```

如需撤销，先预演恢复。

```sh
python scripts/aios.py memory --target PROJECT --restore example-id
python scripts/aios.py memory --target PROJECT --restore example-id --apply
python scripts/aios.py validate --target PROJECT
```

预演结果显示当前记忆和拟执行动作，应用后显示变更结果。归档先将完整条目、原分组和列表位置存入 `docs/ai/memory.archive.json`，再更新生效记忆。恢复后备份仍保留，`archived_ids` 可能包含已恢复的编号。两个文件应一起审查和记录版本。过期条目恢复后仍需重新验证。

每个文件单独原子替换。如果在两次替换之间中断，重试前先核查两份记录。校验和可发现归档意外改动，来源可信性需结合可靠的 Git 历史判断。编号冲突、备份变动、路径重定向或并发写入会阻止操作。如中断后残留 `docs/ai/.memory-write.lock`，先确认没有写入进程并核查两个文件，再仅移除失效的锁。

也可直接运行 `scripts/context.py` 和 `scripts/memory.py`，参数与对应子命令相同。
