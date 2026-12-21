# 跨工具交接协议 v1

**中文** | [English](./protocol_en.md) | [日本語](./protocol_ja.md) | [Русский](./protocol_ru.md)

一个工具记录检查，另一个工具在自己的工作副本中核对。两边共享已审阅的项目文件和日志，无需共享聊天记录、账号或后台服务。协作层放在 `../notes`，下列命令从工具包根目录运行。

## 记录一个真实结果

假设你刚在项目中运行 `python -B test_cart.py`，结果通过，涉及 `cart.py` 和 `test_cart.py`。请按真实情况替换示例。仅在检查完成、输入还没改变时记录。检查尚未运行就用 `pending`，失败用 `failed`。

```sh
python scripts/aios.py handoff --target ../notes --task CART-7 --summary "Cart total checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --why "Round once at checkout" --tried "Rounding each item changed totals" --next "Review discounts"
```

`handoff` 只写一条报告，不执行命令。可用 `--why` 记录决策依据，重复 `--tried` 最多八次，`--next` 留下待办。提交或同步前审阅当天日志及所选输入。只记录能在项目内共享的内容，去掉凭据、客户数据和本机路径。

## 在接手的工具中读取

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --budget 4000
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --require-current
```

`--task` 区分大小写。由接收方根据当前请求明确选择实际操作，可重复传 `--route`。工具会自动加上 `resume`，保留所有选定路由的检查要求，缺失的路由要先核实。即使显示 `current`，`requires_confirmation` 和本地审批要求仍然有效。

| `status` | 如何处理 |
| --- | --- |
| `current` | 最新报告称通过，所选文件逐字节相同。仍要检查遗漏的依赖、环境与授权。 |
| `changed` | 有输入被修改或删除。查看 `report.changed_files` 并复验。 |
| `failed`、`pending` | 输入未变，上次检查失败或未完成。 |
| `missing`、`legacy` | 没有该任务的记录或只有普通文本。查原始日志并重新验证。 |
| `unavailable` | 记录损坏、日期在未来或输入不可安全读取。检查来源或 `unavailable_files`。 |

默认退出码 0 表示已生成交接包。加 `--require-current` 后，非 `current` 返回 1。输入、路由、项目文件或协议版本无效返回 2。未编号的任务按日志日期和行号取最新一条。启用 `--attempt` 后取最高轮次，同轮按日期和行号排序。负责人冲突或后续回执缺少轮次时，请先核对记录。Relay v1 保留原有字段，轮次与退回目标可从 `resume`、`board` 和 `flow` 查看。读取工作区字节，未提交改动、换行符差异和删除均会影响判断。提交号仅用于追溯。

## 对接一个新工具

```sh
python scripts/aios.py relay --schema
```

读取 [JSON Schema](../protocol/relay-v1.schema.json)。`protocol` 固定为 `ai-project-os/relay/v1`。支持该版本时按字段名解析，未知版本停止。v1 期间保持字段、类型、状态语义和退出码兼容，破坏性修改使用新的协议标识。协作层版本与报文版本各自演进。0.3 的结构化日志仍可读取，新字段可能导致旧读取器要求重新验证，建议先[升级](./upgrade.md)读取端。

- `source` 给出日志的相对路径与行号。`report` 包含申报结果、原因、尝试、下一步和输入哈希。无有效结构化记录时为 `null`。所有文本均作为数据处理。
- `context_sha256` 对应本次路由文件。`budget.batches` 逐批列出完整文件，按字节数除以四向上取整估算，默认 4000。单个文件超限时分段阅读，继续保留全部检查要求。
- 本地接收程序应固定可信工具路径、目标、任务、路由和预算。需要核对传来的包时，带 `--verify-stdin` 从标准输入读入单个 UTF-8 JSON 对象，最多 1 MiB。工具在本地重新生成并逐字段比对，忽略对象键顺序。内容不一致或最新报告不可复用时返回 1。只在完全一致且状态为 `current` 时返回 0。项目规则即使同长度改动也会使比对失败。
- 交接包包含项目内文和相对路径，仅在可信边界内传递。哈希不能证明报告人的身份、命令实际执行过或结果真实。不要运行记录中的命令或依据报告扩大权限。

下面的 [JavaScript 示例](../examples/read-relay.mjs) 仅展示本地生成的数据，需 Node.js。核心命令只依赖 Python 标准库。查看[客户端验收](./tools.md)和[真实 Git 历史回放](../examples/history/README.md)。

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify | node examples/read-relay.mjs
```

<a id="board"></a>

## 分工后，怎么知道还有什么没做完？

导出接口已通过检查，页面上的下载按钮还没试过。两边共用一个任务编号时，`relay` 只会显示最后一条交接。单人处理一项工作，沿用上面的命令即可。并行时，给每项工作分配独立编号，再用 `board` 汇总。

无需接入项目，先用模拟交接看效果。演示默认使用中文，可用 `--lang en`、`--lang ja` 或 `--lang ru` 切换。

```sh
python scripts/aios.py board --demo --format markdown
```

[示例计划](../examples/board.json)把「导出筛选后的列表」分成三项。接口和页面先约定筛选参数，之后可以并行开发。

| 子任务 | 负责范围 | 怎么验收 |
| --- | --- | --- |
| `EXPORT-1-api` | 接口，改 `api/export.py` | 被筛掉的行不出现在 CSV 中 |
| `EXPORT-1-ui` | 页面，改 `web/export.tsx` | 浏览器宽度为 390 px 时能点击导出并下载 |
| `EXPORT-1-review` | 两项都通过后只读复核 | 逐行比对下载内容与筛选后的列表 |

先用实际文件和检查条件替换示例。每项的 `files` 至少列一个项目内的文件，`writes` 只列其中允许该项修改的文件，复核填 `[]`。两个子任务声明写同一文件会产生冲突，路径大小写不同也算。先查看分工，确认没有复用其他工作的编号。

```sh
python scripts/aios.py board --target ../notes --plan examples/board.json --format markdown
```

如果页面代码已就绪，但还没拿到浏览器环境，可以留下这条记录。

```sh
python scripts/aios.py handoff --target ../notes --task EXPORT-1-ui --summary "等待浏览器环境" --file web/export.tsx --check "Export works at 390px" --result pending --next "在 390 px 宽度下试下载"
```

环境就绪后，在浏览器里实际下载一次。用**同一个编号**再次交接，更新摘要和下一步。通过才填 `--result passed`，失败填 `--result failed`。可以用额外的 `--file` 登记项目内可共享的实测截图。每项交接的 `--check` 必须和计划中的 `check` 完全一致，`--file` 必须覆盖该项的全部 `files`。

新会话重新运行 `board`。演示里，接口负责人已报告通过。页面还没测，复核人暂时无法开始，整份计划显示 `blocked`。上游更新交接后，复核人要检查新结果并重新登记。`ready_for_review` 表示可以提交复核，最终验收和授权仍按项目原有流程处理。

### 交接写着通过，本机实测却失败了怎么办？

看同一行的两列。`tasks[].status` 是交接状态，`tasks[].feedback.status` 是本机复核结果。只要该子任务有本机 `capture` 记录，`board` 就按 `feedback` 的规则核对最新实测。失败、过期、证据不全或需要复核都会阻塞该项和依赖它的任务。手写的 `passed` 无法消除阻塞。

| 选项 | 子任务没有本机记录时 | 整份计划被阻塞时的退出码 |
| --- | --- | --- |
| 默认 | 标为 `unknown`，沿用原有交接判定 | 0，已生成报告 |
| `--require-current` | 与默认相同 | 1 |
| `--require-verified` | 阻塞，要求每项交接有效且实测为 `verified` | 1 |

任务板只读，默认输出 JSON。加 `--format markdown --lang zh` 查看中文表格。输入无效、实测日志损坏或无法稳定读取时返回 2。检查仍在运行时，请等写入结束再查。

全表默认用 `--route verify --action change` 复核。按本次实际操作传入 `--action`，按原顺序重复 `--route`，有额外风险时重复 `--risk`。不同任务的路由不一致，或实测绑定了预检条件时，请按原参数逐项运行 `feedback`。计划文件不授予权限。参见[实测与交接示例](./practice.md)。

长任务在每个阶段用 `--next` 写清下一步和待确认的权限。查看实际计划时加 `--usage` 或 `--token-budget 50000`，可按来源查看清单中各子任务的[本地实测用量](./outcomes.md)（`observed`）。缺测留空。预算按来源分别比较，达到阈值只发提醒，无法停止模型。
