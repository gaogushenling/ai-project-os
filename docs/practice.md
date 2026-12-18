# 查项目知识、接手任务、复盘失败

**中文** | [English](./practice_en.md) | [日本語](./practice_ja.md) | [Русский](./practice_ru.md)

先在工具包根目录试这三条命令。演示数据是模拟的，换成自己的项目时，把 `../notes` 换成已接入的仓库根目录。

```sh
python scripts/aios.py knowledge --demo --format markdown
python scripts/aios.py learn --demo
python scripts/aios.py board --demo --format markdown
```

| 演示 | 看哪里 |
| --- | --- |
| `knowledge` | 项目 Wiki 列出两条不同的舍入规则，并指出谁引用了还没定义的税率 |
| `learn` | 同一任务连续失败三次，建议暂停。三次尝试只算一个任务样本 |
| `board` | 交接记录与本机实测分开显示，可以看出下一项在等谁 |

## 业务规则有两个版本，该信哪一个？

```sh
python scripts/aios.py knowledge --target ../notes --route verify --format markdown
python scripts/aios.py knowledge --target ../notes --plan knowledge.json --task cart --failure rounding --require total --budget 2000
```

第一行直接读已有的项目资料。第二行需要先按 [knowledge.json](../examples/knowledge.json) 写一份自己的 `knowledge.json`，放在调用目录。每条记录用 `id` 标识，填入 `kind`（`concept` 或 `rule`）、业务范围 `scope`、名称 `key`、简短定义 `summary` 和相对项目根目录的来源 `source`。

用 `signals` 设置关键词，用 `requires` 引用其他条目。相同类型、范围和名称下，摘要相同会提示重复，摘要不同会提示冲突。请查原文再定。可填有效期 `expires`（YYYY-MM-DD），或核实来源后把 `source_sha256` 记为 `sha256`，下次就能发现改动。

任务描述和失败线索会补充阅读材料。预算按估算的 Token 分批，超长文件单列，原有必读项、门禁和确认要求全部保留。加 `--strict` 时，有缺口返回 1。

加 `--format markdown` 输出项目 Wiki，默认沿用项目语言，可选 `--lang zh|en|ja|ru`。Wiki 会列出摘要、来源路径和阅读顺序，分享前请检查这些内容。它不会发布到网上。

## 能把任务交给下一个人了吗？

```sh
python scripts/aios.py board --target ../notes --plan board.json --route verify --require-verified
```

按 [board.json](../examples/board.json) 填写自己的任务清单。默认允许旧项目缺测，标记为 `unknown`。一旦已有实测失败、过期或待核对，就会影响后续任务。`--require-verified` 下，交接或任一项本机检查未核实都返回 1。只有一项工作时直接看 [feedback](./feedback.md)。

[查看任务依赖、写入冲突和退出码](./protocol.md)

## 同一个错误又出现了

```sh
python scripts/aios.py learn --target ../notes --task EXPORT-1-ui --retry-limit 3 --strict
python scripts/aios.py learn --target ../notes --tools tools.json
```

`checks` 里先看 `confidence`。超时等直接信号记为 `observed`，根据检查名称推测的方向记为 `hypothesis`，原因不明就保留 `unknown`。`proposals` 给出依据、建议、验证和回退方法，确认后再决定是否改规则。

`learn --strict` 遇到暂停建议返回 1。要在执行前拦截，在已获准的 [capture](./checks.md) 命令中、分隔符 `--` 之前加 `--retry-limit 3 --run --apply --bind DIGEST`。同一任务、检查、正式验收标记、Git 版本、工作区状态和绑定下，连续三次同样失败（退出码与输出摘要一致，或均超时），第四次返回 2，不执行、不追加记录。

`DIGEST` 是 64 位小写十六进制 SHA-256。接续交接时沿用 [feedback](./feedback.md) 的 `bind`。自行绑定时应覆盖输入、命令和超时设置。日志不会自动识别命令或超时参数变化。

参考 [learn.json](../examples/learn.json) 把 Skill 或 MCP 明确关联到本机 `capture` 返回的 `record.evidence`，保存为 `tools.json`。示例摘要只供演示。报告列出运行次数、耗时和通过率，少于三个已测任务会标为 `low_sample`，无实测为 `unmeasured`。这些数据不能证明某个工具带来了提升。

## 可选的代码导航和会话提醒

```sh
python scripts/aios.py graph --target ../notes --file src/export.py --symbol export_csv --limit 10
```

`graph` 只读当前仓库已有的 `.codegraph/codegraph.db`，按方向列出跨文件关系。索引不可读时查源码，文件已变化或结果截断时回到源码复核。即使摘要一致，也请确认实际调用。不会创建或更新索引。

[hooks.json](../examples/hooks.json) 给出了 [Codex](https://learn.chatgpt.com/docs/hooks) 和 [Claude Code](https://code.claude.com/docs/en/hooks) 的命令式 Hook 配置示例。先审核命令，把脚本、目标目录和任务 ID 换成可信的固定值，再按客户端说明手动合并配置。也可用 `--plan` 加绝对路径替换 `--task`。事件的 `cwd` 必须匹配绝对项目根目录。

`SessionStart` 返回数量提示，`Stop` 默认只提醒未解决项。显式加 `--block-once` 后，遇到失败或冲突才请求一次只读复核，`stop_hook_active` 为真时不再拦截。适配器不会执行事件里的命令，也不会安装或启用 Hook。
