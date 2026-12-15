# 参与 AI Project OS

[English](./CONTRIBUTING.md) | **中文**

可复现的接入问题就是有价值的首次贡献。先跑[离线示例](./examples/README_zh.md)，再从自己的编辑器试一次，记录第一次选错的指令、工作目录或命令。

- [报告接入或升级问题](https://github.com/gaogushenling/ai-project-os/issues/new?template=bug_report.md)，附上最小虚构目录和失败命令。
- [提出工作流建议](https://github.com/gaogushenling/ai-project-os/issues/new?template=workflow.md)，说明用户目标和能证明它达成的证据。
- 报告客户端兼容性时，参照[客户端验收清单](./docs/tools_zh.md)，记录版本、启动目录、覆盖规则和实际读取内容。

提交之前移除凭据、真实交接、内部域名和本机路径。涉及敏感信息的报告不要公开发布。欢迎中英文贡献。

## 提交改动之前

在工具包根目录使用 Python 3.11+ 和 Git 执行以下检查。

```sh
python -m unittest discover -s tests -v
python scripts/aios.py check --demo
git diff --check
```

保持运行时只依赖标准库。新增回归测试，说明用户能观察到的变化，同步两种语言的文档。在临时项目中确认预演无写入且变更可恢复。修改协议时保留上一发布版本的模板基线，测试含本地定制的升级与回退。

## 我们希望收到的反馈

特别欢迎已有规则共存、子仓启动找不到父层、同一错误需要反复纠正等案例。请区分实际观察和推断。演示仅检验本地行为。
