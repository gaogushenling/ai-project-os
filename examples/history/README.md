# 从四次真实提交看交接何时需要复验

**中文** | [English](./README_en.md) | [日本語](./README_ja.md) | [Русский](./README_ru.md) · [返回示例](../README.md)

一个 JSON 文件里有两份清单。只改了其中一份，上次关于另一份的结论还能用吗？在 AI Project OS 的完整 Git 克隆根目录中运行下面两条命令，使用 Python 3.11+ 和 Git 即可。

```sh
python scripts/aios.py case-study
python scripts/aios.py case-study --format json
```

脚本用当前 CLI 在临时目录中重建三条交接。它以 [`142461c`](https://github.com/gaogushenling/ai-project-os/commit/142461c97736e568fb1f7d0ad8dad2862a5564ca)（v0.2.0）为基准，记录推荐目录 `references/recommended-integrations.json` 中 Superpowers 的 `impacts`，以及记忆模板 `assets/project-os/docs/ai/memory.json` 中 `entry_contract` 的 `required` 和 `optional`。每次都对照最初的清单，逐项检查值和顺序，独立判断原结论是否仍成立。

- [`ac65e31`](https://github.com/gaogushenling/ai-project-os/commit/ac65e31e0cdbb1f59800bd5488a5f2e96cdd285a) 切换文档默认语言。三份清单保持原样。
- [`8f714ec`](https://github.com/gaogushenling/ai-project-os/commit/8f714ec807963826b198e870ebf53ed8861274b6) 更新推荐目录。Superpowers 的影响范围新增 `external-write`。
- [`56494f0`](https://github.com/gaogushenling/ai-project-os/commit/56494f0aa944655ba1a50c7146c83a84d4aef3d6)（v0.3.0）保留了这一变化，并将 `file_sha256` 加入可选字段。必填字段保持原样。

| 9 次判断 | 沿用旧结论 | 其中误用 | 结论仍成立但要求复验 |
| --- | ---: | ---: | ---: |
| `history_only` | 9 | 3 | 0 |
| `revision_only` | 0 | 0 | 6 |
| `checked` | 5 | 0 | 1 |

仅信上次通过记录会误用 3 次，其中推荐目录的同一处变更在后两次提交中各计一次。只要提交变动就复验，会重查 6 个依然成立的结论。`resume --require-current` 比较所选文件的字节，拦住全部 3 次失效记录，同时要求复验 1 条仍然成立的结论。可选字段与必填字段共用一个文件，因此即使必填项没变，也需要重新确认。

加 `--format json` 可核对完整提交号、基准清单 `expected` 和逐次读数 `observed`。脚本离线读取原始 Git 对象，不切换分支，不执行旧代码。交接记录为本次重建。样本仅来自本项目的两个文件，九次判断并非相互独立。没有测量客户端表现、耗时或 Token。

若提示缺少历史，请使用完整克隆。浅克隆可在确认 `origin` 指向本项目后，自行联网执行 `git fetch --unshallow origin`。源码压缩包可先体验 `python scripts/aios.py benchmark`。

[下载完整实测数据](./results.json) · [提交可复现的观察结果](../../CONTRIBUTING.md)
