# 作業結果の振り返り

[中文](./review.md) | [English](./review_en.md) | **日本語** | [Русский](./review_ru.md)

実測で見つかった問題を一つ選び、検出できるテストを追加します。次の期間で同じ条件を使って変化を確認します。

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang ja
```

`outcomes.html` を開きます。デモでは初回合格率と再開の正確さは上がりますが、同じエラーが再発します。まず再発を検出するテストを追加します。最小標本数 1 はこの小さな例専用です。

## リポジトリ別の検収結果を取り込む

独立した判定を UTF-8 の JSON 配列として `checks.json` に保存します。タイムゾーン付きの日時と元の証拠の SHA-256 を使います。例は 1 タスクに対する 2 リポジトリの初回判定と、修正後に初回の番号を再利用した判定です。

```json
[
  {"task":"CART-7","repo":"api","at":"2026-02-01T01:00:00Z","attempt":1,"result":"failed","evidence":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
  {"task":"CART-7","repo":"web","at":"2026-02-01T02:00:00Z","attempt":1,"result":"passed","evidence":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
  {"task":"CART-7","repo":"api","at":"2026-02-01T03:00:00Z","attempt":1,"result":"passed","evidence":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}
]
```

```sh
python scripts/aios.py first-attempts --kind demo < checks.json
python scripts/aios.py first-attempts --kind demo --jsonl < checks.json | python scripts/aios.py metrics --stdin --kind demo
```

この例では 1 タスクが不合格です。各リポジトリで最初の正式判定を採用し、一つでも失敗なら不合格、全件合格なら合格、残りは保留です。記録のあるリポジトリだけを扱い、項目の欠落、同時刻の矛盾、初回の欠落はタスク単位で除外します。`counts` の `restarted_attempts` と `excluded_tasks` を確認します。`--jsonl` は有効な観測だけを標準出力に書きます。

## 引き継ぎを確認する

引き継ぐ側が現在のファイルを読む前に、独立した証拠から期待値を定めます。以下は報告が有効と予想される例です。`--event` は未使用の匿名 ID にします。

```sh
python scripts/aios.py recovery-check --target PROJECT --task CART-7 --route verify --expect current --event run-042
```

既定では再現のプレビューです。実際の引き継ぎでは `--kind observed` を指定し、保存には `--apply` を付けます。不一致も記録して終了コード 1 を返します。入力や保存の失敗は 2 です。一致しても権限は付与されません。

## 比較できる変化を見極める

[ローカル記録](./outcomes_ja.md)を使い、連続する同じ長さの期間を比較します。既定の終了日は対象群の最終記録日で、`--until YYYY-MM-DD` で指定できます。時刻は UTC に変換し、手動入力も UTC の日付にします。1.4 の記録も読めます。元の ID と `task-` に小文字の 16 進数 64 桁を付けた派生 ID は統合されます。この形式は自動生成専用です。

```sh
python scripts/aios.py insights --target PROJECT --days 14
python scripts/aios.py insights --target PROJECT --minimum 10 --min-first-pass 0.8 --max-repeat-error 0.2 --min-recovery 0.9
```

片方の分母でも `--minimum` 未満なら件数だけを示します。しきい値は任意で、当期の丸め前の値で判定します。指定時は未達または標本不足で 1 を返します。例の値は説明用です。不明な金額は不明のままです。作業内容、記録範囲、計測元をそろえて比較します。提案によってコードや規則が書き換わったり、公開が承認されたりすることはありません。

信頼できる端末でのみ `--review-ids` を指定します。JSON に再発の多いエラー、直近の初回不合格、再開の誤判定をそれぞれ最大 10 件表示します。イベント ID とハッシュを元の証拠に照合してください。HTML は集計のみです。
