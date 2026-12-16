# 检查 AI Project OS 工作区的接入情况

**中文** | [English](./adoption_en.md) | [日本語](./adoption_ja.md) | [Русский](./adoption_ru.md)

使用 Python 3.11 或更高版本，从工具仓库执行以下命令。将 `<root>` 换成一个产品的协作层根目录。脚本保留在工具仓库。接入范围、初始化、Git 归属及回退见[入门指南](./getting-started.md)。

## 接入前探测

```sh
python -B scripts/detect.py --target <root> --format json
```

初始化前即可探测。清单扫描只覆盖根目录及向下两层，跳过隐藏目录和常见生成目录，最多检查 128 个目录、扫描 4096 个目录项。读取选定清单时，最多取 1 MiB 并多读一个字节判断是否超限。探测跳过链接，不执行项目命令、构建脚本、钩子或 CI。去掉 `--format json` 可查看文本摘要。

当前目标没有本地协作标记时，`detect` 和 `doctor` 会提示可加 `--check-parents`。加上后才逐级核对上级 `docs/ai/project.json` 和 `docs/ai/routes.json` 的文件元数据。该检查不打开上级文件。遇到仅一个标记、链接或不可访问的路径就停止。找到一对标记时，JSON 的 `ancestor_levels` 表示向上几层。检测不到时省略该字段。先核实产品范围，工具不会改换目标或把父级的状态算给子仓。 [Codex 和 Copilot 在子仓里能读到什么？](../examples/cases/README.md#client-discovery)

- `repositories` 列出 Git 标记，包含关联工作树。仓库归属与产品边界仍需另行核实。
- `evidence` 给出 Node、Python、Maven、Compose、CI 和项目指令标记的相对来源路径。探测只列出 Node 直接依赖中可识别的框架名、简单的 Python 版本约束及 Compose 块式服务映射中的直接服务数。GitHub 和 Gitea 的每个工作流目录最多查看 64 项，只报告能识别的常见检查动作，如 `test` 和 `lint`。不输出命令正文、参数及私有依赖名。不解析 YAML 别名、变量或复用工作流。缺失详情表示未确认。
- `commands` 列出未执行的候选命令、工作目录、来源和推断依据。例如，子项目的测试命令应在对应子目录运行。实际运行前先检查脚本内容和钩子。
- `unknown` 提示仍需结合本地情况核实的事项。对外分享报告前先确认文件名与相对路径适合公开。

初始化完成后，先看探测结果和现有工作区改动。如需填写少量确定的命令空位，显式执行以下命令。

```sh
python -B scripts/detect.py --target <root> --apply --format json
```

仅填补 `docs/ai/project.json` 中 `commands` 已有的空字符串或精确为 `TODO` 的占位项。根目录 Node 脚本须属于 `dev`、`test`、`lint`、`build`、`start`、`typecheck`，包管理器须可从声明或锁文件确定，且同名候选没有歧义。写入内容为命令及相对工作目录。保留 null、自定义值、其他数据，子项目和推断命令仅供参考。有变更时文件会重新序列化为带缩进的 UTF-8 JSON。查看差异并实际验证后再依赖这些命令。`applied` 为空表示没有写入字段。成功退出 0，目标或更新失败退出 1。

## 接入后体检

```sh
python -B scripts/doctor.py --target <root> --format json
```

体检只读，调用工具包校验器及本地 Git 查询。四项检查分别报告。

| 检查项 | 可确认的事实 |
| --- | --- |
| `data` | 现有校验器是否报告错误、警告或未补全占位符。详细原因可在本地运行校验器查看。 |
| `entry` | 根目录 `AGENTS.md` 是否提及 `.agents/skills/project-memory/SKILL.md`，且该入口是否提及 `docs/ai/routes.json`。补充缺失引用时保留原有项目规则。 |
| `git` | 选定目录是否为 Git 识别的独立工作树根目录。 |
| `records` | HEAD 是否已包含核心文件、忽略规则和每日日志，相关路径有无待提交改动。无关的工作区文件不在此项范围内。 |

入口未确认时，可以先运行 `python -B scripts/aios.py bridge --target <root> --tool codex`，对照原有规则检查预演给出的入口指引再决定是否应用。

四项均通过且无警告时返回 `ready`，退出 0。其余情况返回 `partial`，退出 1，并列出处理建议。体检无法证明 AI 客户端已加载指令、工具已连通、远端已收到提交或产品已通过验收。这些结果要在实际客户端与目标环境中分别确认。

## 技术栈与本地依赖

`profile` 在本地扫描根目录及两层子目录，默认用编号隐藏清单路径。用 `--show-paths` 在本机定位。`workspace` 和 `relative-path` 表示显式声明，`name-candidate` 只是同名候选。相邻 npm 锁文件仅核对根依赖声明。Skill 与 MCP 健康检查核对项目清单、锁定版本和本地内容，运行状态与上游状态仍需独立确认。

```sh
python scripts/aios.py profile --target ../notes --task "browser test" --format json
```
