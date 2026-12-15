# 任务效果怎么量

**中文** | [English](./outcomes_en.md) | [日本語](./outcomes_ja.md) | [Русский](./outcomes_ru.md)

记录首次验收、重复错误、恢复判断和用量，真实任务、历史回放和演示分别统计。

先在工具仓库运行演示。四条记录中有一条待验。另两项任务首次验收一过一败，首轮通过率为 1/2。三次错误中一次重复，四次恢复判断有三次正确。

```sh
python scripts/aios.py metrics --demo
```

## 记录一条证据

下面是一条模拟记录。保存为 UTF-8 的 `event.jsonl`，每行一个对象。用原始检查结果或可信回执的 SHA-256 替换示例摘要。工具检查字段和重复项，证据真伪仍由记录人核实。不要复制原始提示词、密钥、路径或会话内容。

```json
{"v":1,"id":"sample-1","task":"A","date":"2026-01-01","kind":"demo","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","acceptance":{"attempt":1,"result":"failed"},"failures":["format"],"resume":{"expected":"stale","actual":"current"},"usage":{"source":"client","id":"demo-1","tokens":100}}
```

在工具仓库运行，`PROJECT` 替换为协作根。第一条不写文件，第二条需要 Git 确认 `.agents/local/` 下的记录及锁文件均已忽略。最后一条直接读取标准输入。示例使用支持 `<` 重定向的终端，PowerShell 可用 `Get-Content -Raw -Encoding utf8 event.jsonl | python scripts/aios.py metrics --stdin --kind demo`。

```sh
python scripts/aios.py observe --target PROJECT < event.jsonl
python scripts/aios.py observe --target PROJECT --apply < event.jsonl
python scripts/aios.py metrics --target PROJECT --kind demo
python scripts/aios.py metrics --stdin --kind demo < event.jsonl
```

## 如何解释分母

`observed` 是默认的真实任务，另有 `replay` 回放和 `demo` 演示。每条记录使用唯一 `id`，同一任务各次尝试共用 `task`。按 `date` 和输入顺序排列，可用 `--since`、`--until` 指定含首尾的日期。

首次验收只统计 `attempt=1` 且结果明确的任务。重试通过不能改写首轮失败。缺少首轮和待验另列。

重复率的分母为记录的错误次数。同组此前出现过的错误类别算重复，窗口前的历史也参与判断。`failures: []` 表示已检查无错误，缺失字段表示未知。

恢复准确率比较预先确定的 `expected` 和实测 `actual`。对照权威回执或独立判定填写预期，不能把命令输出同时当作预期。

用量按 `provider`、`client`、`goal` 分列，计量编号全局唯一。可选的 `cost_micros` 以百万分之一货币单位记录实付费用，必须同时写 `currency`。不同来源和币种分别统计，不从词元数推算费用。

没有分母时比率为 `null`。汇总只给计数与摘要，`window_sha256` 可核对当期记录，`history_sha256` 也包含之前用于判断重复的记录。默认文件 `.agents/local/observations.jsonl` 仅留本机。记录前自行保留原始证据，停写并核对备份后再修正误录。

若留下 `.agents/local/observations.jsonl.lock`，先确认写入已停止，核对并备份内容后再移走锁。单条上限 8 KiB，整本上限 32 MiB。
