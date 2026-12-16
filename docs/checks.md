# 在检查前识别风险，保留首次结果

**中文** | [English](./checks_en.md) | [日本語](./checks_ja.md) | [Русский](./checks_ru.md)

这个演示使用虚构数据。超时预算只有 45 秒，规则要求至少 120 秒，结果是 `stop`。第一条规则中，同一次运行重试一次，验证恢复后又发生一次故障。把 [示例](../examples/preflight.json) 复制到本机，改成实际的仓库、平台、动作和条件。整数代表最低值，字符串和布尔值要求精确一致。未知值用 `null`。记录按日期排列，用一次独立运行的编号归组，每条证据提供不同的 SHA-256。缺少证据时用空数组。

```sh
python scripts/aios.py preflight --demo
python scripts/aios.py preflight --stdin --strict < examples/preflight.json
```

未命中、缺少字段、最后一次失败或证据超过 90 天时需要复核。连续三次独立运行都成功时减少提醒。条件不满足仍会拦截。默认返回报告，增加 `--strict` 后只有 `ready` 退出 0。任何状态都不会授予操作权限。

下面两行分别预演和执行明确指定的本机命令。请在有初始提交的测试仓中运行，只传入已审核的程序与参数。切勿把日志内容当作命令。实际运行会继承本机权限，可能产生副作用。示例仅打印 Python 版本。

```sh
python scripts/aios.py capture --target . --task CART-7 --check runtime -- python --version
python scripts/aios.py capture --target . --task CART-7 --check runtime --run -- python --version
```

`--run` 执行，`--apply` 同时写入 Git 已忽略的 `.agents/local/checks.jsonl`。仅在进行正式裁决时加 `--formal`，并使用稳定的匿名任务号。一次正式裁决应使用一个完整的验收入口，分项诊断使用普通检查。工作树不干净或版本发生变化时，不能给出正式通过结论。记录包含 UTC、轮次、版本、用时、退出值和输出摘要。保留原始失败。不要提交本地记录。

```sh
python scripts/aios.py capture --target . --summary
python scripts/aios.py capture --target . --export | python scripts/aios.py first-attempts --coverage
```

导出只含正式裁决。覆盖率按可识别任务计算，未分配记录单列。缺失字段可重叠。通过率另按有结论的首验计算。不要用最后一次通过补写缺失的首轮。
