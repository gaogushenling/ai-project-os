# 按改动规划验收，在新会话复验

**中文** | [English](./feedback_en.md) | [日本語](./feedback_ja.md) | [Русский](./feedback_ru.md)

先体验一项返修。示例中有一项失败后通过，另一项从通过变成失败。打开新建的 `feedback.html`，查看优先处理的检查。示例使用模拟记录，不改项目。

```sh
python scripts/aios.py plan --demo
python scripts/aios.py feedback --demo --html feedback.html --lang zh
```

真实项目用 `plan --target . --task CART-7 --staged` 检查暂存差分，或用 `--base` 加完整提交号核对从基线到 HEAD 的已提交改动。声明路径的格式见[示例](../examples/plan.json)。修复用 `--action fix`，可追加 `--risk boundary` 等风险。仅在工作能独立完成时使用 `--independent`。分级只建议投入方式，保留原生测试、人工审批和独立验收。

已有 Relay v1 的项目可按下面步骤接手。将点号换为目标仓，按实际任务替换编号和动作。先确认交接记录覆盖了业务输入、测试与相关依赖。缺失或变更时先复验并更新交接。

```sh
python scripts/aios.py feedback --target . --task CART-7 --route verify --action fix
```

1. 查看 `checks` 的预期行为和 `bind`。这是结合最新交接、上下文、仓库状态和风险计算的摘要。它与单独的 `plan_sha256` 用途不同。
2. 用 `capture --target . --task CART-7 --check focused --bind HASH --run --apply -- PROGRAM ARGS` 记录你已批准的检查。替换检查名、摘要、程序和参数。逐项选择合适的原生命令。程序继承用户权限，超时只终止直接子进程。保留人工审批和独立复核，不可用空命令冒充。
3. 用相同参数再跑 `feedback`，必要时加 `--strict`。状态非 `verified` 返回 1，输入损坏或正在写入时返回 2。加 `--html` 并指定新的本地文件名可离线查看。

如果有执行前条件，使用 `--preflight-stdin --scope store linux test < examples/preflight.json`，从本机独立指定预期范围并以当天 UTC 日期和真实事实替换示例。未提供时显示未提供。过期或缺少独立范围时要求复核。报告只覆盖交接选定的输入和本机留存记录。工作树有未提交改动时先核查归属。`verified` 表示指定记录与本次检查相符，不保证测试充分，也不批准发布。

交接输入的匹配数只统计文件摘要相同的项。`observed_result` 显示当前绑定下最近一次执行的结果。工作区有改动时，即使命令通过，`state` 仍为 `pending`，请核查改动归属。当前检查失败会阻断交付，包括计划外检查。绑定过期后隐藏旧结果。需要全面核对所有已声明仓库时，仍可使用 `workspace`。

## 一项任务分给多人后，如何接着做？

`--roles` 把现有检查按职责分组。只改文档时一人就够，涉及页面时会列出视觉检查。分工建议不会启动代理或授予写权限。

```sh
python scripts/aios.py plan --demo --roles
```

简单任务沿用单条交接。先用 `plan` 核对范围和验收要求。多项工作需要分别跟进时，按[示例](./protocol.md#board)准备一份清单，给每项分配独立编号、负责人、验收条件和可写文件。先确认接口约定，只有互不依赖、写入范围明确的工作才并行。也可以由同一助手分阶段完成。

按里程碑用 `handoff` 记录真实结果、阻塞和下一步。恢复时先运行 `board`，再按实际动作核对每项的 `relay` 路由和权限。有写入冲突先调整分工。界面改动要在浏览器实测，注明未验证部分。按项目要求独立复核，修复交回原负责人。只用已记录的时间和用量判断是否值得继续并行。
