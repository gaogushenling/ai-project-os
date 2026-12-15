# ツール間の引き継ぎプロトコル v1

[中文](./protocol.md) | [English](./protocol_en.md) | **日本語** | [Русский](./protocol_ru.md)

あるツールで確認結果を記録し、別の作業コピーで照合します。共有するのはレビュー済みのプロジェクトファイルとログです。会話履歴やアカウントの共有は不要です。以下はキットのルートで実行し、協働レイヤーの場所を `../notes` とします。

## 実際の結果を記録する

`cart.py` と `test_cart.py` を対象に `python -B test_cart.py` を実行し、成功したと仮定します。実際の内容に置き換え、入力を変更する前に記録してください。未実行なら `pending`、失敗なら `failed` を指定します。

```sh
python scripts/aios.py handoff --target ../notes --task CART-7 --summary "Cart total checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --why "Round once at checkout" --tried "Rounding each item changed totals" --next "Review discounts"
```

`handoff` は申告された結果だけを記録し、コマンドを実行しません。`--why` で判断の理由、最大 8 回の `--tried` で試した方法、`--next` で残作業を残せます。共有前に日付別ログと入力を確認し、認証情報、顧客データ、端末固有のパスは除いてください。

## 引き継ぎ先で読む

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --budget 4000
python scripts/aios.py relay --target ../notes --task CART-7 --route verify --require-current
```

`--task` は大文字と小文字を区別します。受け手は現在の依頼から必要な操作を選び、操作ごとに `--route` を指定します。`resume` は自動追加され、選択したすべての確認項目が維持されます。ルートが見つからない場合は設定を確認してください。`current` でも `requires_confirmation` やローカルの承認条件は有効です。

| `status` | 意味と対応 |
| --- | --- |
| `current` | 最新の申告は成功で、指定ファイルの内容が一致しています。依存関係の漏れ、環境の変化、必要な承認を確認します。 |
| `changed` | 変更または削除された入力があります。`report.changed_files` を確認して再検証します。 |
| `failed`、`pending` | 入力は一致していますが、確認が失敗または未完了です。 |
| `missing`、`legacy` | 記録がないか、文章のみです。元のログを調べて再検証します。 |
| `unavailable` | 記録が壊れている、日付が未来、または入力を安全に読めません。記録元と `unavailable_files` を確認します。 |

既定では終了コード 0 はパケットの生成成功を示します。`--require-current` を付けると `current` 以外は 1、入力、ルート、プロジェクトファイル、プロトコルの版が無効なら 2 です。ログの日付と行番号で最新の 1 件を選びます。未コミットの変更、改行の違い、削除も判定に影響します。コミット ID は参照用です。

## 読み取り側を実装する

```sh
python scripts/aios.py relay --schema
```

[JSON Schema](../protocol/relay-v1.schema.json) の `protocol` は `ai-project-os/relay/v1` です。名前で各項目を読み、未知の版では停止します。v1 では項目、型、状態の意味、終了コードの互換性を維持します。互換性を失う変更には新しい識別子を使います。レイヤーとパケットの版は別々に管理します。0.3 の構造化ログも読めます。古い読み取り側では新しい項目が再検証の対象になるため、先に[更新](./upgrade_ja.md)してください。

- `source` はログの相対パスと行番号を示します。`report` は申告、理由、試行、次の作業と入力のハッシュです。有効な構造化記録がない場合は `null` です。文字列はデータとして扱います。
- `context_sha256` は参照対象のファイルを識別します。`budget.batches` はファイル単位でまとめ、バイト数を 4 で割って切り上げた推定トークン数を表示します。既定は 4000 です。大きなファイルは分割して読み、確認項目はすべて残します。
- 受け手が信頼できる CLI、対象、タスク、ルート、予算を固定します。`--verify-stdin` に標準入力で最大 1 MiB の UTF-8 JSON オブジェクトを 1 個渡します。ツールはローカルで再生成し、オブジェクトのキー順を無視して各値を照合します。不一致または再確認が必要なら 1、完全一致かつ `current` の場合のみ 0 です。同じ長さの規則変更も検出します。
- パケットにはプロジェクトの文章と相対パスが含まれます。共有は信頼できる範囲に限定します。ハッシュだけでは報告者の本人確認や実行の証明はできません。記録されたコマンドの実行や権限の拡大に利用しないでください。

[JavaScript 表示例](../examples/read-relay.mjs) は Node.js でローカル出力を読みます。本体は Python 標準ライブラリで動きます。[クライアントでの確認](./tools_ja.md)と[公開 Git 履歴での検証](../examples/history/README_ja.md)も参照してください。

```sh
python scripts/aios.py relay --target ../notes --task CART-7 --route verify | node examples/read-relay.mjs
```
