# チームでの作業

[中文](./team.md) | [English](./team_en.md) | **日本語** | [Русский](./team_ru.md)

<a id="worktrees"></a>

## 並行開発とレビュー

再実行のたびに `--attempt` を増やします。`--owner` と `--event claim`、`delegate` または `takeover` で担当者を記録します。結果には同じ番号と担当者を指定し、イベントを省きます。古い結果も履歴に残ります。番号を使う前に全員のツールを更新してください。

`--result pending` に `needs_input`、`needs_approval`、`paused`、`interrupted` を指定し、`board` で確認します。レビューで問題があれば `--return-to` で依存先に戻し、修正後に再確認します。他の作業は維持されます。`--review-file` は `--file` に含めてください。行は 1 から数え、ファイルが変わったら位置を再確認します。

最初のコマンドは読み取り専用です。CSV の例は実際の入力と結果に置き換えてください。重複箇所の確認、マージ、操作の承認は担当者が行います。

```sh
python scripts/aios.py worktrees --target ../project --format markdown
python scripts/aios.py handoff --target ../project --task EXPORT-1-review --attempt 2 --summary "Filter missing" --check "Downloaded CSV matches the filtered list" --result failed --return-to EXPORT-1-api --file api/export.py --file web/export.tsx --review-file api/export.py --line 1
python scripts/aios.py board --target ../project --plan examples/board.json --format markdown
```

<a id="flow"></a>

## ワークフローと手戻り

`feature`、`bugfix`、`refactor`、`review` から選び、出力を UTF-8 の JSON として保存します。ID、担当者、対象ファイル、成果物、確認条件を実際の内容に置き換えます。2 行目はサンプルを読み込みます。

`stages` は担当と利用予定の Skill、MCP を記述します。自動インストールや権限付与は行いません。`paused` を `true` にすると、その工程と依存先の後続作業が停止します。人が成果物を確認し、JSON の `review_key` を `reviewed` に `{"by":"reviewer","key":"実際の値"}` として記録します。入力、上流の記録、実測が変われば再確認します。公開権限はプロジェクトの規則に従います。

実測を必須にするには `--require-verified` を指定します。独自の Git フィルターやサブモジュールがある場合は、外部プログラムの起動を避けるため別途確認してください。

実測用のタスク ID の形式 `[A-Za-z0-9][A-Za-z0-9._-]{0,79}`

```sh
python scripts/aios.py flow --template bugfix
python scripts/aios.py flow --input examples/flow.json --target ../project --format markdown
```
