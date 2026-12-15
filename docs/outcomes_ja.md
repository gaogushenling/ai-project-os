# 作業結果の測定

[中文](./outcomes.md) | [English](./outcomes_en.md) | **日本語** | [Русский](./outcomes_ru.md)

初回検収、エラーの再発、再開判定、使用量を記録します。実測、再現、デモを分けて集計します。

ツールのルートでデモを実行します。4 件のうち 1 件が保留です。初回判定が確定した 2 タスクのうち 1 件が合格し、3 件のエラーのうち 1 件が再発、4 件の再開判定のうち 3 件が正解です。

```sh
python scripts/aios.py metrics --demo
```

## 証拠の記録

以下はデモ用です。UTF-8 の `event.jsonl` に 1 行 1 件で保存します。実測時は信頼できる検証結果の SHA-256 に置き換えます。ツールは形式と重複を検査します。記録の根拠は別途確認し、プロンプト、鍵、パス、会話本文を保存しないでください。

```json
{"v":1,"id":"sample-1","task":"A","date":"2026-01-01","kind":"demo","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","acceptance":{"attempt":1,"result":"failed"},"failures":["format"],"resume":{"expected":"stale","actual":"current"},"usage":{"source":"client","id":"demo-1","tokens":100}}
```

`PROJECT` を共同作業ルートに置き換えます。最初はプレビューです。書き込みには `.agents/local/` 配下の記録とロックの両方が Git の無視対象である必要があります。最後の例は標準入力から読みます。`<` 対応のシェルを使うか、PowerShell では `Get-Content -Raw -Encoding utf8 event.jsonl | python scripts/aios.py metrics --stdin --kind demo` を使います。

```sh
python scripts/aios.py observe --target PROJECT < event.jsonl
python scripts/aios.py observe --target PROJECT --apply < event.jsonl
python scripts/aios.py metrics --target PROJECT --kind demo
python scripts/aios.py metrics --stdin --kind demo < event.jsonl
```

## 分母の読み方

既定は実測の `observed` です。再現は `replay`、デモは `demo` を指定します。イベントごとに一意の `id`、再試行には共通の `task` を使います。`date` と入力順で並べ、`--since` と `--until` の両端を含めます。

初回合格率は `attempt=1` で結果が確定したタスクのみを数えます。再試行での合格は初回の失敗を変更しません。初回の欠落と保留を別に示します。

再発率の分母は記録されたエラー総数です。同じ群で過去に記録された種類は期間開始前も参照します。`failures: []` は確認済みでエラーなし、項目の省略は不明です。

再開の正確さは事前に定めた `expected` と実測 `actual` の一致で判断します。正解は独立した受領記録などで確認します。

使用量は `provider`、`client`、`goal` 別に集計します。計測 ID は全体で一意です。請求額が分かる場合だけ通貨単位の百万分の一で `cost_micros` と `currency` を併記します。異なる出所や通貨は合算せず、トークンから費用を推定しません。

分母がない比率は `null` です。`window_sha256` は対象期間、`history_sha256` は再発判定に使う以前の記録も含みます。`.agents/local/observations.jsonl` はローカル専用です。証拠は別途保管し、訂正前に書き込みを止めてバックアップを確認します。

`.agents/local/observations.jsonl.lock` が残った場合は書き込みの停止を確認し、内容を点検してバックアップしてから退避します。上限は 1 件 8 KiB、全体 32 MiB です。
