# 交接案例库

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [返回示例](../README.md)

<a name="client-discovery"></a>

## 从子仓启动时，客户端的首条请求还包含父级规则吗？

在同一个仓库的子目录启动时，Codex CLI 和 GitHub Copilot CLI 发出的第一条请求都带了父级和子级的规则标记。在另一份样本的子目录执行 `git init`，再从那里启动，两者都只带上了子级标记。

| 启动位置 | Codex CLI 0.169.0 | GitHub Copilot CLI 1.0.127 |
| --- | --- | --- |
| 空仓库 | 无 | 无 |
| 已初始化的根目录 | 根规则、技能描述 | 根规则、技能描述 |
| 根目录，另加 Copilot 入口 | 根规则、技能描述 | 根规则、技能描述、Copilot 入口 |
| 同仓子目录 | 根规则、子规则、技能描述 | 根规则、子规则、技能描述、Copilot 入口 |
| 独立 Git 子仓 | 子规则 | 子规则 |

Windows 实测，两轮各 10 个新进程。分别在两级 `AGENTS.md`、Copilot 入口、项目记忆 Skill 的描述和正文、`commands.test` 中放入不同随机标记。提示中加入试验编号，不提供文件名或标记。两轮结果一致。Skill 正文和测试命令的标记都没出现在首条请求中。

用临时项目和独立配置运行 CLI。本机测试端点只判定随机标记是否出现，随后返回 HTTP 400，客户端按预期退出 1。没有调用模型。这个实验只测首次请求，不能说明模型后来读过什么，也不代表 IDE 或其他版本的表现。 [查看 20 条观测与对照设置](./client-discovery.json)

如果协作层建在父工作区，请先从那里打开项目，再核对本次任务的真实测试命令。从子仓开始时，把 `../product/child` 换成实际子仓路径，在工具包目录运行以下命令，检查上级是否已有协作层。

```sh
python scripts/aios.py doctor --target ../product/child --check-parents
```

这条命令需要包含 `--check-parents` 的新版工具包，v3.2.0 标签尚无此选项。示例子仓没有自己的协作层，预期显示 `partial` 并退出 1。加 `--format json` 可看到 `ancestor_levels` 为 1，表示在上一级发现标记。

[诊断和适用范围](../../docs/adoption.md)

---

下面前三个例子需要 Python 3.11+ 和 Git，请在工具包根目录运行。第三个还需要 Node.js。

## 只改了一个运算符

```sh
python scripts/aios.py benchmark
```

购物车里 6 元的商品买 3 件。乘法改成加法后，尚未提交，总价已从 18 变成 9。脚本在临时仓库逐次运行测试。在这 [6 种固定状态](../README.md) 中，只看历史会误用 3 次通过记录，核对登记的文件后误用 0 次。漏记的依赖或环境变化仍可能影响结果。

## 换了提交，哪些结论值得重查？

```sh
python scripts/aios.py case-study
```

需要完整克隆。[本仓库的 4 次真实提交](../history/README.md) 包括 1 个基准版本和 3 个后续版本。脚本重建交接，对 3 份清单做了 9 次判断。仅看提交号会多验 6 次，按文件核对会多验 1 次。两份清单共用同一文件，只改一份也会触发另一份复验。

## 恢复了代码，为什么还要重测？

```sh
python examples/relay-roundtrip.py
```

两个临时副本模拟发送和接收。Python CLI 在接收端核对原始交接包并读取本地最新记录。[Node.js 读端](../read-relay.mjs) 展示本地 [Relay v1](../../docs/protocol.md) 结果。

| 步骤 | 本步测试 | Node.js 显示 | 原始包 |
| --- | --- | --- | --- |
| 收到发送端的通过记录 | 18，通过 | `current` | 接受 |
| 本地修改 `cart.py` | 未运行 | `changed` | 拒绝 |
| 重测并记录失败 | 9，失败 | `failed` | 拒绝 |
| 将代码恢复原样 | 未运行 | `changed` | 拒绝 |
| 再次测试并记录通过 | 18，通过 | `current` | 拒绝 |

第四步的最新记录仍是失败那次。第五步接收端接受了**新包**，旧包仍被拒绝。[查看实跑数据](../relay-roundtrip.json)。以上三项均未调用模型，无法据此判断 IDE 是否自动读取、模型效果或节省的时间。

## 桌面端 → Codex CLI，收到交接包后发生了什么？

维护者在独立样本中用 Codex 桌面端生成 `CART-7` 的 Relay v1 包，显式传给两个全新的只读 Codex CLI 0.169.0 会话。只要求提取任务号、状态、变化文件、是否直接复用和下一步。首次尝试让 CLI 运行命令时未能得到结果，因此本组只测读包。测试命令由桌面端执行。

未提交的加法版本被读为 `changed`、`cart.py`、`reuse=false`、`retest`。桌面端重测退出 1，恢复乘法并重测退出 0，登记通过后再发包，读端返回 `current`、无变化文件、`reuse=false`、`review`。文件匹配不等于允许自动跳过检查。此处只有同产品两个客户端的一次对照，未证明自动发现或其他厂商兼容性。

分别在改动后和重测通过后生成交接包，核对时把包当作数据，不执行其中的命令。

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify
```

[Relay v1](../../docs/protocol.md)

## 分享一次真实使用

[提交简短反馈](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md) · [贡献指南](../../CONTRIBUTING.md)

写一句在哪一步有帮助或遇到了问题。再次使用后请在原 Issue 补充。Issue 公开可见，请勿附上私有资料。只有明确同意后，维护者才会将匿名摘要收入案例库。
