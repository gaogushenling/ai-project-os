# 多仓项目实战

**中文** | [English](./workspace_en.md) | [日本語](./workspace_ja.md) | [Русский](./workspace_ru.md)

## 给现有项目升级

用已核实的协作根目录替换 `PROJECT`。工具在本地执行。先在原检出运行第一组只读命令。

```sh
python scripts/aios.py doctor --target PROJECT --deep
python scripts/aios.py portable-locks --target PROJECT --dry-run
python scripts/aios.py upgrade --target PROJECT --dry-run
```

### 如何看体检结果

`doctor --deep` 额外核对交接路由、文件和审批条件。缺少必要检查时返回 1。`mcp_local_artifact_locks` 只说明本地制品的锁记录齐全。它不读取制品或启动服务。`catalog-unlisted` 表示当前目录未收录。

原始 Skill 和合集摘要匹配后，可运行 `portable-locks --target PROJECT --apply` 并审查锁文件差分。保留 `content_sha256`，给各技能补充 `portable_sha256`。常见 UTF-8 文本允许 CRLF 与 LF 转换。二进制、未知扩展名及交接输入仍核对原始字节。新装技能后重新预演。原字节已变时回到可信检出核实来源。

[升级说明](./upgrade.md)包含 1.0.0 模板迁移和回退。两份自定义入口可先用 `--native --dry-run --diff` 预演，审阅后再用 `--native --apply` 附加指针。

## 从长文档中定位一条记录

在 `docs/ai/routes.json` 的 `verify` 路由中，保留现有 `read` 和 `gates`。若项目允许按段查阅，给 `read` 追加已有文件 `docs/ai/notes.yaml`，并在路由中增加以下字段。

```json
{"lookup": ["docs/ai/notes.yaml"]}
```

```sh
python scripts/aios.py focus --target PROJECT --route resume --route verify --query timeout
```

`focus` 扫描本机文件，仅输出文件摘要、行号和统计。`ranges` 从 1 开始，包含两端。按字面查找，不区分大小写。标题采用 Markdown 的 # 语法，YAML 采用顶层键与缩进两格的 `- id:`。查询词未全部命中或无法分段时保留全文。多条路由中只要有一条要求通读，就保留全文。入口、记忆索引、门禁和确认要求始终保留。检索仅供定位，重试前核对相关完整规则。

`total_bytes` 和 `selected_bytes` 按原文件字节计数。`estimated_tokens` 采用每 4 字节约 1 个词元。需要本地实测时，预先安装可选的 `tiktoken`，将 `TIKTOKEN_CACHE_DIR` 指到已缓存并校验的词表，追加 `--tokenizer o200k_base`。按整文件和独立片段分别计数，不含对话、工具开销、缓存或账单。

## 多个仓库如何分工

在 `docs/ai/project.json` 的 `repositories` 中列出 `{"path":"."}` 和实际子仓，如 `{"path":"api"}`。可在下方命令追加 `--file api/README.md`。只检查声明根和指定路径的上级目录，未声明或无效的 Git 边界会阻止通过。HEAD 与工作树摘要分别记录，不能据此断言文件已提交。

```sh
python scripts/aios.py workspace --target PROJECT --route verify
python scripts/aios.py memory --target PROJECT --review --format json
```

在记忆条目里用 `scope` 区分项目，用 `decision_key` 标识决策，用 `failure_key` 跟踪跨记录的同类错误。没有决策键时用整组触发词比较。`trigger_overlaps` 仅提示局部重叠。检查 `conflicts`、`recurring_failures` 和 `stale_candidates`，回到原始证据核实。复核不会自动合并、删除或延长有效期。
