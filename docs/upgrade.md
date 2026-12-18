# 升级协作层

**中文** | [English](./upgrade_en.md) | [日本語](./upgrade_ja.md) | [Русский](./upgrade_ru.md)

工具包 v3.5.0 沿用 3.2.0 协作模板和 Relay v1。已有 3.2.0 模板的项目只需更新工具包，保留现有项目文件，无需执行初始化或升级。

从工具仓库运行以下命令，使用 Python 3.11 或更高版本。把 `../notes` 换成已有协作层根目录。先检查未提交改动并暂停其他写入。先执行第一行，审阅后再执行第二行。

```sh
python scripts/aios.py upgrade --target ../notes --dry-run
python scripts/aios.py upgrade --target ../notes --apply
```

默认预演只列出文件操作。需要查看逐行差异时，可在升级或回退的 `--dry-run` 后加 `--diff`。输出可能包含项目私有指令，请只在可信终端查看。实际写入时不接受此选项。

省略操作参数也只预演，预演不创建文件。工具只升级 `AGENTS.md` 和 `.agents/skills/project-memory/SKILL.md`，保留项目事实、路由、记忆、日志、已安装能力、锁和忽略规则。新路由需另行比对。完成后检查差异，按所属仓库流程记录经审查的协议变更。涉及 Git 的操作仅限保存备份前的本地只读忽略检查。

从 3.1.0 升级时，保留 `docs/ai/project.json` 中的 `record_language` 和全部历史日志。只想检查现有接入状态时，运行 `python scripts/aios.py doctor --target ../notes` 即可，无需重新初始化。

[在检查前识别风险，保留首次结果](./checks.md) · 从 2.0 升级沿用 Relay v1、已有观测和本地规则。新日志放在 Git 忽略的本机目录。

[按改动规划验收，在新会话复验](./feedback.md) · 从 2.3 升级保留历史数据和本地规则。复验只读取当前检出中的检查记录。

## 从 1.4 升级到 2.0

2.0 继续兼容 Relay v1、观测记录 v1 和既有 `ai-project-os:native:v1` 指针。已有指针的项目无需重写入口。若从 1.3 经 1.4 升级到 2.0 并要撤销两次更新，请先使用 2.0 的备份编号还原 1.4，再用上一次的编号还原 1.3。每次回退前都先预演并检查本地差异。

## 接入两份项目自有的指令

如果 `AGENTS.md` 和 `.agents/skills/project-memory/SKILL.md` 都由项目维护，且均无模板版本标记，可以用 `--native` 接入。两份文件都要有内容，协作层需通过普通校验。先在协作层根目录检查版本说明和原有门禁。核对第一条命令的差异后再执行第二条。

```sh
python scripts/aios.py upgrade --target ../notes --native --dry-run --diff
python scripts/aios.py upgrade --target ../notes --native --apply
```

命令在每份原文末尾追加一个 `ai-project-os:native:v1` 标记块，分别连接项目记忆和任务路由。原文逐字节保留，已有的 Codex 指针仍然有效。请在块外维护项目规则和版本说明。此命令不为原文指定模板版本。

新标记块沿用项目的记录语言，未设置时使用中文。若要切换到英文、日文或俄文，在上述两条命令中都加上 `--lang en`、`--lang ja` 或 `--lang ru`。后续普通 `upgrade` 会识别完整的双入口，重复执行不会新增内容。两份标记块需语言相同，缺少其中一份、重复、改写或指定其他语言都会停止操作。

多仓工作区只对选定的协作层执行一次。入口或备份路径穿过嵌套 Git 仓库时，工具会停止。`--native` 不能和 `--from-version` 或 `--rollback` 同时使用。按下文的通用回退命令恢复两份原文。

## 保留本地定制

工具按文件识别版本。先用上面的预演命令核对每份协议的 `change` 或 `preserve` 状态。请勿手动改版本标记来跳过合并，也不要用 `init --force` 覆盖定制指令。

- 单个 `<!-- AI Project OS 0.2.0 -->`、`<!-- AI Project OS 0.3.0 -->`、`<!-- AI Project OS 1.0.0 -->`、`<!-- AI Project OS 1.3.0 -->`、`<!-- AI Project OS 1.4.0 -->`、`<!-- AI Project OS 2.0.0 -->`、`<!-- AI Project OS 2.3.0 -->`、`<!-- AI Project OS 3.0.0 -->`、`<!-- AI Project OS 3.0.1 -->` 或 `<!-- AI Project OS 3.1.0 -->` 标记会选用相应版本的完整模板，与本地文件和 `3.2.0` 模板做三方合并。两个文件可以来自不同版本，无需指定 `--from-version`。
- 只有一条 `<!-- AI Project OS 3.2.0 -->` 标记时，工具保留该文件及其本地规则。标记只表明版本，无法证明内容完整。任一文件存在重复、残缺、相互冲突或不支持的标记，整次升级都会停止。
- 如果项目原有的 `AGENTS.md` 没有版本标记，且完整保留了 `bridge --tool codex` 生成的指针，升级会保留整个入口文件，只合并项目记忆技能。指针被改动时，先手工核对。
- 无标记的旧版仍兼容 `be6078b`。若文件完整保留该版本的原始模板，即使在前后加了本地说明，工具也能识别。若模板内部已有修改，先查 Git 历史。仅在确认基于该版本后，才为预演和应用命令同时加上 `--from-version be6078b`。其他来源需人工比对。

升级只修改入口文件。已有 `.agents/local/observations.jsonl` 保留原样，工具不会读取其内容或将其放进回退备份。升级和回退都不会创建或清空观测记录。

工具合并互不重叠的行级修改，保留本地 UTF-8 BOM 和 CRLF。若修改重叠或同一位置插入了不同内容，两份协议都不会写入。请对照旧基线、本地规则和新模板手工处理冲突，复核后重新预演。

## 回退到先前版本

有实际更新时，工具先在 `.agents/local/upgrades/` 保存原文、来源和目标版本及升级后应有的文件哈希。记录可能含项目私有指令，限本地保存。仅使用本项目可信升级输出中的回退 ID，该 ID 为记录内容的 SHA-256。

在 Git 工作树内，工具先用 `git check-ignore` 核实即将生成的具体 JSON 文件是否被忽略，再创建备份目录和写入协议。Git 无法确认时会停止升级。可检查后续的反向规则和下级 `.gitignore` 是否覆盖了 `.agents/local/`，处理后再预演和应用。单独预演不会生成或检查备份 ID。Git 工作树外的目录仍可使用本地备份。

将 `ROLLBACK_ID` 替换为升级时输出的完整编号。先检查预演，再执行恢复。

```sh
python scripts/aios.py upgrade --target ../notes --rollback ROLLBACK_ID --dry-run
python scripts/aios.py upgrade --target ../notes --rollback ROLLBACK_ID
```

回退前先核验备份和全部受影响文件。只要一份文件在升级后又有改动，就停止整批回退，需人工对照备份原文。回退后保留记录。

写入前后均执行普通协作层校验，错误会阻止操作。每个文件单独原子替换。捕获到写入或校验失败时，工具尝试恢复操作前的原始字节，遇到并发改动会拒绝覆盖。进程意外终止、存储故障或并发写入仍可能需要人工恢复，请保留独立备份。需要将警告也视为失败时，另行运行[严格校验](./getting-started.md)并加上 `--strict`。
