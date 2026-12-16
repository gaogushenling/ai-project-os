# 检查上下文与维护记忆

**中文** | [English](./maintenance_en.md) | [日本語](./maintenance_ja.md) | [Русский](./maintenance_ru.md) · [入门指南](./getting-started.md)

从工具包根目录运行下列命令，使用 Python 3.11 及以上版本。把 `PROJECT` 换成协作层根目录。以下报告均可离线生成。任务描述和编号里不要包含敏感信息。

## 记录检查结果，续办时核对文件

假设 `APP-1` 涉及购物车总价。先在项目目录里单独运行 `python -B test_cart.py`，再回到工具包根目录记录实际结果。示例假设检查已通过。请换成项目自己的命令、文件和结果。

```sh
python scripts/aios.py handoff --target PROJECT --task APP-1 --summary "Cart totals checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --next "Review discounts"
python scripts/aios.py resume --target PROJECT --task APP-1 --limit 3
python scripts/aios.py resume --target PROJECT --task APP-1 --require-current
```

`handoff` 在已有的 `docs/ai/logs/` 目录下向当天的 `YYYY-MM-DD.md` 追加一条记录。`--task` 使用稳定编号，`--summary` 简述进展，`--check` 填检查命令或说明，`--result` 选 `passed`、`failed` 或 `pending`。可用 `--next` 写下一步或接手人。**命令只记录你的声明，不会执行 `--check`。** 退出码 `0` 表示已写入，即使报告的结果为 `failed`。参数无效、输入不可读或日志写入失败时返回 `2`。各项用单行文本，不含凭证、网址或绝对路径。整条记录最多 8192 字节。

重复 `--file` 列出影响检查的实现、测试和配置。支持 1 至 32 个相对协作根目录的普通文件，每个最多 32 MiB。避开链接、私密文件和交接日志。`evidence.files` 记录原始字节的 SHA-256。根仓的 `HEAD` 可用时记入 `revision`，仅供追溯。无关提交不影响比较，已列文件即使只改了换行符也会触发变化。未列的依赖、运行环境和产品验收仍需单独核实。

`resume` 区分编号大小写，按日期从新到旧、同日从下往上返回记录，默认最多 3 条。普通查询即使返回空数组也可成功。`--require-current` 只判断最新一条，退出码为 `0` 或 `1` 时均输出 JSON。

| 退出码 | 如何处理 |
| --- | --- |
| `0` | 最新声明为 `passed` 且 `evidence.status` 为 `unchanged`。核对本次工作范围和门禁。 |
| `1` | 缺少记录、最新一条为旧格式、报告未通过或文件无法确认一致。`changed` 时检查 `changed_files` 中被修改或删除的路径。`unavailable` 时排查不可读输入、损坏记录或未来日期。重跑受影响的检查并追加新记录。 |
| `2` | 检查参数和日志路径，确认日志可安全读取。 |

保留旧的 `- [handoff:APP-1] ...` 文本。查清当前任务状态后，若仍需续办，按相同编号重新验证并追加 `handoff`。无需改写历史，也不能从旧摘要推断本次检查已通过。

## 复核记忆引用的文件

在 `docs/ai/memory.json` 的某条有效记忆内可选填 `file_sha256`。保留原有字段，每个相对路径对应一份由 64 个十六进制字符组成的摘要。下例只展示新增字段。请用本次检查通过时 `evidence.files` 中的实际值替换示例值。

```json
{
  "file_sha256": {
    "cart.py": "05b8a309e1af5915745ae402758b35ea4c30d8d5e8a78b178a4fb296877476ab"
  }
}
```

```sh
python scripts/aios.py memory --target PROJECT --review --format json
```

`--review` 只读。先看 `review_ids` 和 `suggestions`。这里的 `changed_files` 与 `invalid_references` 列出的是**记忆编号**。前者表示内容变化，后者提示路径、文件可读性或摘要格式有问题。先修复引用，检查通过后再更新证据、`verified_at` 和摘要。未提供映射的条目仍参与到期和冲突检查。若出现 `promote_correction`，先确认多个案例是否同因，再补回归测试或提出范围明确的规则供评审。

## 分批读取并保留门禁

```sh
python scripts/aios.py context --target PROJECT --route resume --route verify --budget 4000 --format json
```

`--budget` 是每批预计的令牌数。按路由顺序查看 `budget.batches`。`fits` 表示一批可读完，`split` 表示分多批，`oversize` 表示有单个文件超限。执行前分段读完 `budget.oversize` 所列文件。分批保留全部文件、门禁和确认要求。

## 生成本地体检报告

```sh
python scripts/aios.py doctor --target PROJECT --deep --task APP-1 --budget 4000 --html report.html
```

报告汇总接入状态、指定编号的最新交接、记忆复核、上下文预算和工具建议。`report.html` 相对当前工作目录解析。请使用可写目录下的新文件名，已有文件不会被覆盖。可追加 `--lang zh`、`--lang en`、`--lang ja` 或 `--lang ru` 选择 HTML 语言。未指定时先用项目记录语言，未设置时回退到中文。此参数只影响 HTML，终端建议仍为英文。

`doctor` 的退出码反映接入状态。`0` 为 `ready`，`1` 为 `partial`，参数错误或无法创建报告时为 `2`。即使接入就绪，交接也可能需要复验。自动判断时使用上面的 `resume --require-current`。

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
