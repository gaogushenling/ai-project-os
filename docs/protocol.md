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

默认退出码 0 表示已生成交接包。加 `--require-current` 后，非 `current` 返回 1。输入、路由、项目文件或协议版本无效返回 2。只看最新一条，先按日志文件日期、再按行号排序。读取工作区字节，未提交改动、换行符差异和删除均会影响判断。提交号仅用于追溯。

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
