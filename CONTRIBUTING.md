# 参与 AI Project OS

**中文** | [English](./CONTRIBUTING_en.md) | [日本語](./CONTRIBUTING_ja.md) | [Русский](./CONTRIBUTING_ru.md)

[分享一次交接结果](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report.md) · [实测案例](./examples/cases/README.md)

[让你的 AI 试读交接](https://gaogushenling.github.io/ai-project-os/read-handoff/) · 无需安装

用 Claude Code 或 Cursor 试读了 A、B 两份样本？欢迎在 [#1](https://github.com/gaogushenling/ai-project-os/issues/1) 简述 AI 各自建议怎么做。评论公开，请勿粘贴原始对话。

可复现的接入问题就是有价值的首次贡献。先跑[离线示例](./examples/README.md)，再从自己的编辑器试一次，记录第一次选错的指令、工作目录或命令。

- [报告接入或升级问题](https://github.com/gaogushenling/ai-project-os/issues/new?template=bug_report.md)，附上最小虚构目录和失败命令。
- [提出工作流建议](https://github.com/gaogushenling/ai-project-os/issues/new?template=workflow.md)，说明用户目标和能证明它达成的证据。
- 报告客户端兼容性时，参照[客户端验收清单](./docs/tools.md)，记录版本、启动目录、覆盖规则和实际读取内容。

提交之前移除凭据、真实交接、内部域名和本机路径。涉及敏感信息的报告不要公开发布。欢迎使用中文、英文、日文或俄文参与。

## 提交可复现的观察结果

下面两种方式任选其一。用完整克隆重放[本仓库的历史案例](./examples/history/README.md)时运行第一条命令。已有真实配对观测时，按[配对格式](./examples/README.md)在本地准备 `pairs.json`，运行第二条。

```sh
python scripts/aios.py case-study --format json
python scripts/aios.py benchmark --pairs pairs.json --format json
```

配对实测请固定任务、版本、可见证据、模型和工具配置，在独立新会话中轮换两组的运行顺序。事先写清计时起止点，以及如何判断回答正确、任务完成和重复错误。保留失败、无改善和变慢的样本，未测量的 Token 留空或填 `null`。

[提交实测反馈](https://github.com/gaogushenling/ai-project-os/issues/new?template=evidence.md)时注明版本、公开可复现的步骤、匿名汇总和限制。请勿附上原始会话或私有项目文件。

## 提交改动之前

在工具包根目录使用 Python 3.11+ 和 Git 执行以下检查。

```sh
python -m unittest discover -s tests -v
python scripts/aios.py check --demo
git diff --check
```

保持运行时只依赖标准库。新增回归测试，说明用户能观察到的变化，同步四种语言的文档。在临时项目中确认预演无写入且变更可恢复。修改协议时保留上一发布版本的模板基线，测试含本地定制的升级与回退。

## 文档语言

中文是默认语言，文件名不加语言后缀。英文、日文、俄文分别使用 `_en.md`、`_ja.md`、`_ru.md`。保留每页的语言导航，正文链接指向同语种文档，命令保持可运行。旧的 `_zh.md` 文件保留为中文入口。

## 我们希望收到的反馈

特别欢迎已有规则共存、子仓启动找不到父层、同一错误需要反复纠正等案例。请区分实际观察和推断。演示仅检验本地行为。
