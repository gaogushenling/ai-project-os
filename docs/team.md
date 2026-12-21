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

<a id="flow"></a>

## 工作流与返工

先运行第一行查看模板。把输出保存为 UTF-8 JSON，换成项目的任务号、负责人、文件、交付物和验收条件。`feature`、`bugfix`、`refactor`、`review` 都可以作为起点。第二行演示如何读取已有清单。

`stages` 按任务号声明角色和可用的 Skill、MCP。工具清单只描述计划，不负责安装或授权。把 `paused` 设为 `true` 可以暂停该项及依赖它的工作。需要人工复核的阶段，先读 JSON 中的 `review_key`，核对成果后把 `reviewed` 填为 `{"by":"reviewer","key":"实际指纹"}`。输入、上游交接或关联实测变化时重新复核。手填记录只用于协作，发布仍按项目权限办理。

`--require-verified` 要求有本机实测记录。含自定义 Git 过滤器或子模块的仓库需单独核对，避免在读取状态时触发其他程序。

实测任务号需符合 `[A-Za-z0-9][A-Za-z0-9._-]{0,79}`

```sh
python scripts/aios.py flow --template bugfix
python scripts/aios.py flow --input examples/flow.json --target ../project --format markdown
```

<a id="trial"></a>

## 规则对照与回退

先用示例看报告。实际对照时把 `learn` 的一条建议放在 `proposal`，填入两版规则各自的版本和 SHA-256。相同任务、相同输入的两份独立结果组成一对，记录首次通过、返工次数和已有计量。三组数据分开统计，历史回放 `replay`、实际试用 `observed`、上线观察 `watch`。没有计量的记录不计入相应分母。示例的 `demo` 保持为 `true`，只有真实数据才用 `false`。

至少 3 对实测有改善才建议小范围试用。单项由通过变失败、返工总数增加，或可比的耗时、Token、调用量、费用任一合计增加超过 20%，都会提示退化。上线后出现退化会建议回退。阈值用于提醒，仍需核对证据来源和样本代表性。

复盘暂停规则时可把 `pairs` 留空，加入下方 `retry_replay`，用 `--target ../project` 读取本机检查记录。每个 `evidence` 来自独立标注的历史检查，`expected_pause` 表示当时是否应暂停。报告单列误停和漏停。只读比较，不执行候选规则。

```json
{"retry_replay":{"baseline_limit":3,"candidate_limit":2,"cases":[{"evidence":"<sha256>","expected_pause":false}]}}
```

```sh
python scripts/aios.py trial --input examples/trial.json --format markdown
```

<a id="dashboard"></a>

## 本地工作台

[打开工作台示例](https://gaogushenling.github.io/ai-project-os/workbench/)

第一条命令生成示例，用浏览器打开 `workbench.html`，点击任务查看详情。已有项目用第二条，以最近的交接为入口，不用补写工作流。只有交接时，页面不推断依赖、可执行性或授权。计划模式用第三条，替换成项目的清单。检查结果与交接记录分开展示，可加 `--require-verified` 要求实测。

省略 `--html` 输出 JSON。默认读取已有的 `docs/ai/knowledge-index.json`，也可通过 `--index` 指定。`--trial` 可挂接规则对照文件。工作台是生成时的本地快照，可能包含项目内容，请保存在仓库以外。再次生成要用新文件名。

接入其他工具时，最后一行输出任务事件。读到最后的 `snapshot` 后保存 `digest`，下次用 `--since` 传回。变化时按 `task_ref` 替换整个快照，未变化时不重复返回事件。轮询间的短暂状态可能遗漏。默认省略原始任务号、路径与正文。摘要仍可关联，按项目隔离保存。`--include-ids` 可显式带上符合限制的任务号。此接口不发送消息，也不执行操作。

```sh
python scripts/aios.py dashboard --demo --html workbench.html
python scripts/aios.py dashboard --target ../project --recent 10 --worktrees --html ../recent.html
python scripts/aios.py dashboard --target ../project --plan examples/flow.json --html ../plan.html
python scripts/aios.py events --target ../project --plan examples/flow.json --format jsonl
```

严格验收时，工作台和事件接口都加 `--require-verified`

协作设计参考了 [Orca](https://github.com/stablyai/orca) 的任务调度和工作树管理，以及 [LoopForge](https://github.com/Tencent/LoopForge) 的规则试验与持续观察。可用 `events` 在本地对接其他工具。具体适配器由使用方配置，本项目不依赖这两个产品。
