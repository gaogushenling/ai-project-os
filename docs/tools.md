# 多个 AI 工具共享项目规则

**中文** | [English](./tools_en.md) | [日本語](./tools_ja.md) | [Русский](./tools_ru.md)

跨工具续办时，用 [relay 协议](./protocol.md) 在接收方重新核对最新报告和当前任务的所有路由。旧记录、日志中的命令和交接包都不能替代当前授权。

用一份项目事实供不同客户端读取。优先在协作层根目录打开编辑器。先看客户端实际加载了哪些指令，已经读到正确入口时可以跳过适配。

| 客户端与官方说明 | 工具选项 | 协作层根目录下的文件 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/guides/agents-md/) | `codex` | `AGENTS.md`，指向项目记忆 |
| [Claude Code](https://code.claude.com/docs/en/memory) | `claude` | `CLAUDE.md` |
| [Cursor 项目规则](https://cursor.com/docs/context/rules) | `cursor` | `.cursor/rules/ai-project-os.mdc` |
| [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions) | `copilot` | `.github/copilot-instructions.md` |

## [Codex 和 Copilot 在子仓里能读到什么？](../examples/cases/README.md#client-discovery)

如果从独立子仓启动，先确认客户端能否看到父级规则。下面两条命令只检查指定目标，并额外查找上级协作文件的标记。

```sh
python scripts/aios.py detect --target ../product/child --check-parents
python scripts/aios.py doctor --target ../product/child --check-parents
```

[诊断和适用范围](./adoption.md)

## 接入存量项目

先初始化协作层。如果已有 `AGENTS.md` 没有引用项目记忆，在工具包根目录先预览将要追加的文字。示例项目位于 `../notes`。

```sh
python scripts/aios.py bridge --target ../notes --tool codex
python scripts/aios.py bridge --target ../notes --tool codex --apply
```

客户端需要另一个入口时，选择对应工具选项，检查预览后再应用。

```sh
python scripts/aios.py bridge --target ../notes --tool claude
python scripts/aios.py bridge --target ../notes --tool claude --apply
```

已有 Markdown 的字节原样保留，重复运行不会重复添加。托管段被修改或同名 Cursor 规则已被占用时需要人工核对。如果已有语义相同、写法不同的指令，预览时注意去重。提交前审阅差异。移除时仅移除 `ai-project-os:begin` 到 `ai-project-os:end` 之间的完整托管段，或移除本次新建且从未改动过的入口文件。

## 在客户端中验收

请在独立工具包目录运行下方核对命令，将 `../notes` 换成目标根目录。使用项目级 Skill 时，在已初始化的项目根目录运行 `python -B .agents/skills/ai-project-os/scripts/aios.py context --target . --route verify`。

在项目根目录新建会话，要求客户端只读列出适用的指令文件、测试工作目录和测试任务的首个验证要求，不要编辑或执行命令。与 `docs/ai/project.json` 和 `python scripts/aios.py context --target ../notes --route verify` 的结果核对。平常在子仓库打开会话时，也在子目录重复检查。记录客户端版本、启动目录、实际读取来源及覆盖项。

自动化测试覆盖入口生成、原规则保留和重复执行。客户端的实际加载受版本、设置和工作目录影响，需要分别核实。添加入口不会授予权限、启用外部能力或复制记忆。
