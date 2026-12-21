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
