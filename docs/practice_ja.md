# プロジェクトの知識を調べ、作業を引き継ぎ、失敗を振り返る

[中文](./practice.md) | [English](./practice_en.md) | **日本語** | [Русский](./practice_ru.md)

まずツールキットのルートで、サンプルデータを使った次の 3 つのデモを実行します。実際の作業では、以下の `../notes` を導入済みリポジトリのルートに置き換えます。

```sh
python scripts/aios.py knowledge --demo --format markdown
python scripts/aios.py learn --demo
python scripts/aios.py board --demo --format markdown
```

| デモ | 確認すること |
| --- | --- |
| `knowledge` | 端数処理の規則が 2 通りあり、未定義の税率をどの項目が参照しているかがわかる |
| `learn` | 同じ失敗が 3 回続くと一時停止を提案。同じタスクなら 3 回試しても 1 件として数える |
| `board` | 引き継ぎの記録とローカルでの確認結果を見比べ、どの作業が前の工程を待っているかを調べる |

## 業務ルールが 2 通りあるときは

```sh
python scripts/aios.py knowledge --target ../notes --route verify --format markdown
python scripts/aios.py knowledge --target ../notes --plan knowledge.json --task cart --failure rounding --require total --budget 2000
```

1 行目は既存のプロジェクト情報を使います。2 行目を実行するには [knowledge.json](../examples/knowledge.json) を参考に、作業ディレクトリに `knowledge.json` を用意します。各項目に `id`、`kind`（`concept` または `rule`）、適用範囲 `scope`、名称 `key`、要約 `summary`、プロジェクトルートからの相対パス `source` を記入します。

キーワードを `signals` に、参照先の ID を `requires` に指定します。種類、範囲、名称が同じで、要約が一致する場合は重複、異なる場合は矛盾の可能性を示します。出典で判断してください。有効期限 `expires`（YYYY-MM-DD）を指定したり、原文を確認してから `source_sha256` を `sha256` に転記して変更を検出したりできます。

タスクの内容と失敗の手掛かりに応じて資料を追加します。推定トークン数で読む順番を区切り、上限を超えるファイルを明示します。必読資料、検証項目、承認の条件は残ります。`--strict` では未解決の項目があると終了コード 1 を返します。

`--format markdown` でプロジェクトの言語の Wiki を出力します。`--lang zh|en|ja|ru` で変更できます。共有前に要約、パス、読む順番を確認してください。自動公開はしません。

## 次の担当者に渡せるか

```sh
python scripts/aios.py board --target ../notes --plan board.json --route verify --require-verified
```

[board.json](../examples/board.json) を自分のタスクに合わせて編集します。従来のプロジェクトでは実測がなくても既定で `unknown` として扱えます。失敗、古い実測、要確認の結果があると後続の作業は待機します。`--require-verified` では引き継ぎや実測に未確認の項目があると 1 を返します。単独の作業には [feedback](./feedback_ja.md) が使えます。

[依存関係、書き込みの競合、終了コード](./protocol_ja.md)

## 同じ失敗が続いたら

```sh
python scripts/aios.py learn --target ../notes --task EXPORT-1-ui --retry-limit 3 --strict
python scripts/aios.py learn --target ../notes --tools tools.json
```

`checks` の `confidence` を確認します。タイムアウトなどの観測事実は `observed`、検証名からの推測は `hypothesis`、原因不明は `unknown` です。ルールを変える前に `proposals` の根拠、改善案、検証方法、戻し方を確認します。

`learn --strict` は一時停止を勧めるときに 1 を返します。実行を制限するには、承認済みの [capture](./checks_ja.md) コマンドの `--` の前に `--retry-limit 3 --run --apply --bind DIGEST` を追加します。タスク、検証、正式判定の区分、リビジョン、未コミット変更の有無、バインド値が同じで、終了コードと出力のハッシュが同じ失敗、またはタイムアウトが 3 回続くと、4 回目は実行も記録もせず 2 を返します。

`DIGEST` は小文字の 16 進数 64 桁の SHA-256 です。引き継ぎには [feedback](./feedback_ja.md) の `bind` を使います。独自に計算する場合は入力、コマンド、タイムアウト設定を含めてください。後者の 2 つの変更はログだけでは判別できません。

[learn.json](../examples/learn.json) を参考に `tools.json` を用意します。各 Skill や MCP を使ったローカルの `capture` の `record.evidence` で例の値を置き換えます。実行回数、所要時間、合格率を集計し、実測したタスクが 3 件未満なら `low_sample`、0 件なら `unmeasured` と表示します。これだけで効果の因果関係は判断できません。

## 必要に応じてコードの参照と通知を使う

```sh
python scripts/aios.py graph --target ../notes --file src/export.py --symbol export_csv --limit 10
```

`graph` はリポジトリにある `.codegraph/codegraph.db` からファイル間の参照を方向別に読み取ります。ファイルの変更や件数の上限に注意し、ハッシュが一致しても呼び出し元をソースで確認します。使えない場合はソースを検索します。索引の作成や更新は行いません。

[hooks.json](../examples/hooks.json) は [Codex](https://learn.chatgpt.com/docs/hooks) と [Claude Code](https://code.claude.com/docs/en/hooks) のコマンドフックの例です。コマンドを確認し、信頼できる固定値でスクリプト、対象ディレクトリ、タスク ID を指定してから、各クライアントの手順に従って手動で設定を統合します。`--task` の代わりに `--plan` と絶対パスを指定できます。イベントの `cwd` はプロジェクトルートの絶対パスと一致する必要があります。

`SessionStart` は件数を返します。`Stop` は既定で未解決項目を通知します。`--block-once` を付けると失敗や競合の際に読み取り専用での確認を一度だけ求めます。`stop_hook_active` が真なら再度止めません。イベント内のコマンドは実行せず、フックのインストールや有効化も行いません。
