# 一次可复现的跨会话交接

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [返回首页](../README.md)

[真实项目案例](./history/README.md) · [跨工具协议 v1](../docs/protocol.md)

在临时项目中生成一份可直接解析的交接包，运行 `python scripts/aios.py demo --packet`。接手时用 `relay` 同时查看上次检查、决策依据、失败尝试、下一步和当前项目的检查要求。

```sh
python scripts/aios.py demo --packet
```

在工具包根目录执行以下命令。只需 Python 3.11+ 和 Git，无需网络、密钥或模型。

```sh
python scripts/aios.py demo
```

| 场景 | 初始条件 | 验证内容 |
| --- | --- | --- |
| [单仓库](./single-repository/) | Python 项目清单 | 预演没有写入，初始化后尚未提交时接入仍不完整 |
| [多仓库工作区](./multi-repository/) | 前端和 Java 接口各有独立 Git | 探测识别两个子仓，父仓不包含子仓代码或 Git 链接 |
| [已有规范的项目](./existing-project/) | 已有关于笔记导入的项目规则 | 即使数据校验通过，体检仍能发现入口未接通。接通后原文字节保持不变 |

演示仅把样例文件复制到临时目录并在其中创建本地示例提交。它填入示例事实，检查路由并验证协作层。随后为 `DEMO-7` 写下校验通过的交接记录，再加一条编号相近的 `DEMO-70`。新进程必须只取回前者。最终体检应显示 `ready`，临时目录会自动清理。

```sh
python scripts/aios.py demo --scenario existing-project --format json
python scripts/aios.py demo --scenario multi-repository
```

## 怎样评估真实效果

选择同一任务、提交和客户端设置，在两份临时副本中分别新建会话。保留其中一份原样，另一份接入协作层。让两个会话定位测试命令及执行目录、恢复同一条交接记录、说明待验收事项。确保两边都能查到相同的原始证据。

每轮记录答对项数、人工纠正次数和耗时。重复多次，保留失败样本，报告项目、模型、试验次数与耗时中位数。仅在客户端实际测量时报告 Token 用量。演示命令只报告文件体积和接入结果，无法据此推断模型质量或节约了多少时间。

## 用六种状态检查交接结论能否复用

在工具包根目录运行以下命令。脚本在临时 Git 仓库里记录 `CART-7` 的一次通过结果，再逐步改动示例。每一步都实际运行购物车测试，并核对登记的 `cart.py` 和 `test_cart.py`。

```sh
python scripts/aios.py benchmark --html cart.html
```

`cart.html` 是 `logic-change` 阶段的独立体检报告。请选择未占用的 `.html` 路径，已有文件不会被覆盖。`--lang` 只控制 HTML 语言，可选 `zh`（默认）、`en`、`ja`、`ru`。要查看六种状态的完整数据，可单独运行 `python scripts/aios.py benchmark --format json`。

| 状态 | 变化 | 测试退出码 | 输入核对 |
| --- | --- | --- | --- |
| `baseline` | 原始测试通过 | 0 | `unchanged` |
| `docs-only` | 提交无关文档等文件 | 0 | `unchanged` |
| `local-change` | 本地将乘法改成加法，尚未提交 | 1 | `changed` |
| `logic-change` | 提交这处逻辑错误 | 1 | `changed` |
| `restored` | 恢复原始计算逻辑 | 0 | `unchanged` |
| `test-change` | 只把测试期望值从 18 改为 19 | 1 | `changed` |

`reuse` 是接受旧结果的次数，`false_reuse` 是其中当前测试失败的次数。仅看历史通过记录（`history_only`）复用 6 次，误用 3 次。核对输入（`checked`）复用 3 次，误用 0 次。这组固定样例的 `model_runs` 为 0，无法据此判断 AI 效率、耗时或 Token 用量的变化。

## 汇总配对会话的实测记录

将下面的两条记录保存为 UTF-8 编码的 `pairs.json`。示例中的数字均为虚构，仅用于演示格式。`--pairs` 只汇总输入数据，不运行购物车样例，也不能与 `--html` 一起使用。

```json
[{"pair":"cart-01","variant":"baseline","seconds":18.5,"correct":true,"completed":true,"repeated_errors":0,"corrections":1,"tokens":480},
 {"pair":"cart-01","variant":"aios","seconds":21,"correct":true,"completed":true,"repeated_errors":1,"corrections":0,"tokens":null}]
```

```sh
python scripts/aios.py benchmark --pairs pairs.json --format json
```

输入是一个非空 JSON 数组。每个非空字符串 `pair` 标识同一任务、代码版本和客户端配置下的一对试验。每对必须恰有一条 `variant` 为 `baseline` 的记录和一条为 `aios` 的记录。`seconds` 是有限非负数。`correct` 和 `completed` 分别表示结果是否正确、任务是否完成，均为布尔值。`repeated_errors`、`corrections` 和实测 `tokens` 均为小于 2⁵³ 的非负整数。未测量 Token 时省略 `tokens` 或填 `null`。

`pairs` 是配对数。两组分别报告耗时中位数 `median_seconds`、Token 中位数 `median_tokens`、正确和完成次数，以及重复错误和人工纠正的总次数。只要任一记录缺少 Token 实测值，两组 `median_tokens` 都为 `null`。脚本不会核实两次会话的条件是否一致，也不会推断效率提升。
