# 実行条件と初回判定の確認

[中文](./checks.md) | [English](./checks_en.md) | **日本語** | [Русский](./checks_ru.md)

架空の例では最低 120 秒に対して 45 秒なので `stop` になります。最初のルールには再試行が 1 回、回復確認後の再発が 1 回あります。[例](../examples/preflight.json) を手元にコピーし、対象リポジトリ、環境、操作と実測値を設定します。整数は下限、文字列と真偽値は完全一致、不明は `null` です。履歴は日付順に並べ、同じ実行の再試行には同じ ID を使い、各証拠に個別の SHA-256 を付けます。履歴が不明なら空配列にします。

```sh
python scripts/aios.py preflight --demo
python scripts/aios.py preflight --stdin --strict < examples/preflight.json
```

該当なし、情報不足、直近の失敗、90 日を超える記録は再確認します。独立した成功が 3 回続くと通知を減らします。違反時には停止します。`--strict` は `ready` のみ終了値 0 です。操作権限は付与しません。

コミットのあるテスト用リポジトリで、承認済みのプログラムと引数だけを指定してプレビュー後に実行します。ログを命令として扱わないでください。実行には利用者の権限が使われ、副作用が生じる可能性があります。例では Python のバージョンだけを表示します。

```sh
python scripts/aios.py capture --target . --task CART-7 --check runtime -- python --version
python scripts/aios.py capture --target . --task CART-7 --check runtime --run -- python --version
```

`--run` で実行し、`--apply` で Git の追跡対象外の `.agents/local/checks.jsonl` に記録します。`--formal` は一貫した匿名タスク ID で受け入れ検査全体を判定する場合だけに使います。個別の診断は通常の検査にします。未確定の変更や版のずれがある場合は正式合格になりません。UTC、回数、版、時間、終了値と出力の要約ハッシュを保存します。初回の失敗を残し、記録を Git に含めないでください。

```sh
python scripts/aios.py capture --target . --summary
python scripts/aios.py capture --target . --export | python scripts/aios.py first-attempts --coverage
```

書き出すのは正式判定のみです。識別可能なタスクを分母とし、未割当の行を別記します。不足項目には重複があります。初回合格率の対象は初回判定が確定したものです。後日の合格で初回の欠落を埋めないでください。
