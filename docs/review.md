# 项目复盘与持续改进

**中文** | [English](./review_en.md) | [日本語](./review_ja.md) | [Русский](./review_ru.md)

从已记录的结果找出值得复验的环节。先选一项问题，补充能暴露该问题的测试，再用下一期同口径的结果核对变化。

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang zh
```

打开 `outcomes.html`。模拟演示中，第二期的首次验收和恢复准确率提高了，但同类错误再次出现。先为这个错误补一条回归测试。演示特意把最小样本设为 1，只用于说明报告。

## 导入跨仓验收

把独立验收结果保存为 UTF-8 JSON 数组 `checks.json`。每条记录要有带时区的判定时间和原始证据的 SHA-256。示例的三次判定来自同一个任务，两个仓库都给出首次验收结果，其中一个仓库返修后重用了第 1 轮编号。

```json
[
  {"task":"CART-7","repo":"api","at":"2026-02-01T01:00:00Z","attempt":1,"result":"failed","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
  {"task":"CART-7","repo":"web","at":"2026-02-01T02:00:00Z","attempt":1,"result":"passed","evidence":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
  {"task":"CART-7","repo":"api","at":"2026-02-01T03:00:00Z","attempt":1,"result":"passed","evidence":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}
]
```

```sh
python scripts/aios.py first-attempts --kind demo < checks.json
python scripts/aios.py first-attempts --kind demo --jsonl < checks.json | python scripts/aios.py metrics --stdin --kind demo
```

预期只有一个未通过的任务。每仓按时间取第一份正式裁决，跨仓汇总时任一失败即失败，全部通过才通过，其余待定。仅统计有记录的仓，缺字段、同刻冲突或缺少首轮的任务单独排除。检查 `counts`，特别是 `restarted_attempts` 和 `excluded_tasks`。`--jsonl` 将可用事件输出到标准输出。

## 核对一次真实续办

先从权威验收记录确定预期，再由接手的会话读取当前文件。下面以一份预计仍有效的回执为例。`--event` 应是未用过的匿名编号。

```sh
python scripts/aios.py recovery-check --target PROJECT --task CART-7 --route verify --expect current --event run-042
```

默认按回放预演。真实接手才使用 `--kind observed`，确认记录后再加 `--apply`。不匹配时也写入真实结果，退出 1。请求或写入失败退出 2。命中不代表已获操作授权。

## 判断改善是否可信

将真实样本写入[本地记录](./outcomes.md)后，做相邻两个等长时段的比较。默认截至这一组的最后记录日，必要时用 `--until YYYY-MM-DD` 明确截止日。时间戳转换成 UTC，手工录入用 UTC 自然日。保留原有 1.4 日志。原始任务编号与其派生的 `task-` 加 64 位小写十六进制摘要会合并；不要将这种保留形式当作其他任务名。

```sh
python scripts/aios.py insights --target PROJECT --days 14
python scripts/aios.py insights --target PROJECT --minimum 10 --min-first-pass 0.8 --max-repeat-error 0.2 --min-recovery 0.9
```

任一期分母低于 `--minimum` 时保留计数，不给出趋势。只有显式设置门槛才执行检查。示例门槛仅供说明，按本期原始分数判定，未达标或样本不足返回 1。缺少金额保持未知。仅对任务构成、采集范围和计量来源一致的时期解释变化。结果用于复核，不会自动改写规则、修改代码或批准发布。

仅在可信终端使用 `--review-ids`。JSON 增加本期重复最多的错误类别、最近未通过的首轮和恢复误判，每类最多 10 项。按事件编号和证据摘要回到原始回执。HTML 始终只展示汇总。
