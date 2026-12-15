# タスクの引き継ぎを再現する

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md) · [トップへ戻る](../README_ja.md)

[実際のプロジェクトでの検証](./history/README_ja.md) · [引き継ぎ仕様 v1](../docs/protocol_ja.md)

`python scripts/aios.py demo --packet` で一時プロジェクトの引き継ぎデータを生成できます。`relay` は直近の確認結果、判断の理由、失敗した試み、次の作業、現在の確認条件をまとめて表示します。

```sh
python scripts/aios.py demo --packet
```

Python 3.11 以上と Git を用意し、キットのルートで次のコマンドを実行します。ネットワーク接続、API キー、モデルは不要です。

```sh
python scripts/aios.py demo
```

| シナリオ | 初期状態 | 確認する内容 |
| --- | --- | --- |
| [単一リポジトリ](./single-repository/) | Python のプロジェクト定義 | プレビューでは書き込まれず、初期化後も未コミットの間は `partial` と判定される |
| [複数リポジトリ](./multi-repository/) | Web クライアントと Java API | 双方の Git ルートが検出され、親のインデックスに子のコードや Git リンクが含まれない |
| [既存プロジェクト](./existing-project/) | ノートを取り込む際の独自ルール | データが正しくても参照漏れを検出でき、参照を追加しても既存の指示がバイト単位で保たれる |

デモはサンプルファイルだけを一時ディレクトリにコピーし、その中でローカルコミットを作成します。サンプルのプロジェクト情報を入力し、ルートと設定を検証します。`DEMO-7` に検証成功の記録を残した後、紛らわしい番号の `DEMO-70` も記録します。別のプロセスが前者だけを取得でき、最終診断が `ready` になれば成功です。実行後は一時ディレクトリが削除されます。

```sh
python scripts/aios.py demo --scenario existing-project --format json
python scripts/aios.py demo --scenario multi-repository
```

## 実際の作業で効果を確かめる

同じコミットから作業用コピーを二つ作り、片方だけに協働レイヤーを導入します。両方で同じ根拠資料を参照できるようにします。同じクライアント設定で新しいセッションをそれぞれ開始し、テストコマンドと実行ディレクトリの特定、同じ引き継ぎの復元、未確認の受け入れ条件の説明を依頼します。

各回の正答数、人が訂正した回数、所要時間を記録します。複数回試し、失敗も含めてプロジェクト、モデル、試行回数、所要時間の中央値を報告します。トークン数はクライアントで実測できた場合に限って記載してください。デモが示すのはファイルサイズとローカル設定の確認結果です。モデルの品質や短縮時間は別途測定してください。

## 6 つの状態で引き継ぎ結果の再利用を確認する

キットのルートで次のコマンドを実行します。スクリプトは一時 Git リポジトリで `CART-7` のテスト合格を記録し、サンプルに段階的に変更を加えます。各段階でカートのテストを実行し、記録済みの入力ファイル `cart.py` と `test_cart.py` を照合します。

```sh
python scripts/aios.py benchmark --html cart.html
```

`cart.html` は `logic-change` の時点で作成する単独の診断レポートです。既存ファイルは上書きしないため、未使用の `.html` パスを指定してください。`--lang` で指定できるのは HTML の言語だけです。`zh`（既定）、`en`、`ja`、`ru` から選べます。6 つの状態の詳細は `python scripts/aios.py benchmark --format json` を別途実行して確認できます。

| 状態 | 変更内容 | テスト終了コード | 入力の照合結果 |
| --- | --- | --- | --- |
| `baseline` | 元のテストに合格 | 0 | `unchanged` |
| `docs-only` | ドキュメントなど無関係なファイルをコミット | 0 | `unchanged` |
| `local-change` | ローカルで乗算を加算に変更し、まだコミットしない | 1 | `changed` |
| `logic-change` | 誤った計算処理をコミット | 1 | `changed` |
| `restored` | 元の計算処理に戻す | 0 | `unchanged` |
| `test-change` | テストの期待値だけを 18 から 19 に変更 | 1 | `changed` |

`reuse` は過去の合格結果を採用した回数、`false_reuse` はそのうち現在のテストが不合格だった回数です。履歴だけを参照する `history_only` では 6 回の採用中 3 回が誤りです。入力を照合する `checked` では 3 回の採用中、誤りは 0 回です。この固定サンプルでは `model_runs` は 0 です。AI の作業効率、所要時間、トークン使用量の変化は測定していません。

## ペアにしたセッションの実測値を集計する

次の 2 件を UTF-8 の `pairs.json` として保存してください。例の数値はすべて架空で、形式を示すためのものです。`--pairs` は入力データだけを集計し、カートのサンプルを実行しません。`--html` との併用はできません。

```json
[{"pair":"cart-01","variant":"baseline","seconds":18.5,"correct":true,"completed":true,"repeated_errors":0,"corrections":1,"tokens":480},
 {"pair":"cart-01","variant":"aios","seconds":21,"correct":true,"completed":true,"repeated_errors":1,"corrections":0,"tokens":null}]
```

```sh
python scripts/aios.py benchmark --pairs pairs.json --format json
```

入力は空でない JSON 配列です。`pair` には空白だけではない文字列を指定し、タスク、リビジョン、クライアント設定が同じ 2 回の試行を識別します。各ペアには `variant` が `baseline` の記録と `aios` の記録が 1 件ずつ必要です。`seconds` は有限の非負数、`correct` と `completed` はそれぞれ正答とタスク完了を表す真偽値です。`repeated_errors`、`corrections`、実測した `tokens` は 2⁵³ 未満の非負整数です。未測定の場合は `tokens` を省略するか `null` にします。

`pairs` はペア数です。各グループについて、所要時間の中央値 `median_seconds`、トークン数の中央値 `median_tokens`、正答回数、完了回数、同じ誤りを繰り返した回数と利用者による訂正回数の各合計を表示します。トークン数の実測値が 1 件でも欠けると、両グループの `median_tokens` は `null` になります。試行条件の一致の確認や、効率向上の判定は行いません。
