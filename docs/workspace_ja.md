# 複数リポジトリでの実践

[中文](./workspace.md) | [English](./workspace_en.md) | **日本語** | [Русский](./workspace_ru.md)

## 既存プロジェクトを更新する

`PROJECT` は確認済みの共同作業ルートに置き換えます。まず元の作業ツリーで以下の読み取り専用コマンドを実行します。

```sh
python scripts/aios.py doctor --target PROJECT --deep
python scripts/aios.py portable-locks --target PROJECT --dry-run
python scripts/aios.py upgrade --target PROJECT --dry-run
```

### 診断結果の読み方

`doctor --deep` は引き継ぎの経路、入力、承認条件も確認します。必須の検査が欠けると終了コード 1 を返します。`mcp_local_artifact_locks` はローカル配布物のロック情報が揃った件数です。実体の読み取りやサービスの起動は行いません。`catalog-unlisted` は現在のカタログに掲載がないことを示します。

元のスキルとコレクションのハッシュが一致したら `portable-locks --target PROJECT --apply` を実行し、差分を確認します。`content_sha256` を残し、スキルごとに `portable_sha256` を追加します。一般的な UTF-8 テキストの CRLF と LF の変換に対応します。バイナリ、未知の拡張子、引き継ぎ入力は元のバイトで照合します。追加インストール後は再度プレビューし、元のバイトが異なる場合は信頼できる作業ツリーで出所を確認します。

[更新ガイド](./upgrade_ja.md)に 1.0.0 のテンプレートと復元方法があります。独自の入口が二つあれば `--native --dry-run --diff` で差分を確認し、`--native --apply` で参照を追記します。

## 長い資料から該当箇所を探す

`docs/ai/routes.json` の `verify` にある `read` と `gates` を維持します。部分参照が許される場合のみ、既存の `docs/ai/notes.yaml` を `read` に追加し、同じ経路に次の項目を設定します。

```json
{"lookup": ["docs/ai/notes.yaml"]}
```

```sh
python scripts/aios.py focus --target PROJECT --route resume --route verify --query timeout
```

`focus` はローカルのファイルを調べ、ハッシュ、行範囲、集計値を返します。`ranges` は 1 起算で両端を含みます。大文字と小文字を区別せず文字列を検索します。Markdown の # 見出し、YAML の最上位キーと空白二つで字下げした `- id:` が目印です。未一致の語がある場合や区切りがない場合は全文を残します。選択した経路の一つでも全文が必要なら全文を優先します。入口、記憶索引、検査、承認条件は維持します。再試行前に該当規則を全文確認してください。

`total_bytes` と `selected_bytes` は元のバイト数です。`estimated_tokens` は 4 バイトを 1 トークンとして概算します。ローカルで数えるには別途 `tiktoken` を用意し、検証済みの辞書を保存した `TIKTOKEN_CACHE_DIR` を指定して `--tokenizer o200k_base` を追加します。ファイル全体と抽出範囲を個別に数えます。会話、ツール、キャッシュ、料金は対象外です。

## リポジトリの所属を確認する

`docs/ai/project.json` の `repositories` に `{"path":"."}` と実在する子リポジトリ（例 `{"path":"api"}`）を列挙します。下のコマンドに `--file api/README.md` を追加できます。宣言したルートと対象パスの祖先だけを検査します。未宣言または無効な Git 境界があれば失敗します。HEAD と作業ファイルのハッシュは別々に取得するため、コミット済みかは別途確認します。

```sh
python scripts/aios.py workspace --target PROJECT --route verify
python scripts/aios.py memory --target PROJECT --review --format json
```

記憶には範囲を表す `scope`、判断の識別子 `decision_key`、再発を追う `failure_key` を使えます。判断の識別子がなければトリガー全体を比較します。`trigger_overlaps` は部分一致です。`conflicts`、`recurring_failures`、`stale_candidates` を元の証拠と照合してください。自動統合、削除、期限延長は行いません。
