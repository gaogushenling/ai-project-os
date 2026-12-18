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

<a id="board"></a>

## 分担した作業の残りを確認する

CSV 出力 API の確認は済みましたが、画面のダウンロードボタンはまだ試していません。同じタスク ID を使うと、`relay` に表示されるのは最後の引き継ぎだけです。一人で一つの作業を進める場合は上の手順で十分です。分担するときは作業ごとに ID を付け、`board` で一覧を確認します。

プロジェクトに導入する前に、模擬データで引き継ぎを試せます。デモの既定言語は中国語です。日本語で表示するには `--lang ja` を追加します。

```sh
python scripts/aios.py board --demo --format markdown
```

[計画の例](../examples/board.json)では、絞り込んだ一覧のエクスポートを三つに分けます。絞り込みに使うパラメーターが決まれば、API と画面を並行して開発できます。

| タスク | 担当と変更範囲 | 確認すること |
| --- | --- | --- |
| `EXPORT-1-api` | API 担当が `api/export.py` を変更 | 条件から外れた行が CSV に含まれない |
| `EXPORT-1-ui` | 画面担当が `web/export.tsx` を変更 | ブラウザー幅 390 px でもボタンを押してダウンロードできる |
| `EXPORT-1-review` | 両方の確認後に読み取り専用でレビュー | ダウンロードした内容と絞り込み後の一覧を一行ずつ照合する |

パスと確認条件は実際のプロジェクトに合わせます。各タスクの `files` にプロジェクト内のファイルを一つ以上指定し、そのうち変更できるものだけを `writes` に記載します。レビューでは `[]` を指定します。二つのタスクが同じファイルを変更対象にすると、パスの大文字と小文字が違っても競合します。記録の前に分担と ID の重複がないかを確認します。

```sh
python scripts/aios.py board --target ../notes --plan examples/board.json --format markdown
```

画面の実装が終わり、ブラウザーの利用を待っている場合は、次のように記録します。

```sh
python scripts/aios.py handoff --target ../notes --task EXPORT-1-ui --summary "ブラウザーの利用待ち" --file web/export.tsx --check "Export works at 390px" --result pending --next "幅 390 px でダウンロードを確認する"
```

ブラウザーが使えるようになったら実際にダウンロードします。**同じ ID** で概要と次の作業を更新し、再度引き継ぎを記録します。成功を確認した場合のみ `--result passed`、失敗時は `--result failed` を使います。プロジェクト内で共有できる実際のスクリーンショットも `--file` で追加できます。各記録の `--check` は計画の `check` と完全に一致させ、`files` にある全ファイルを `--file` で指定します。

次のセッションで `board` を再実行します。デモでは API は合格し、画面の確認は保留中です。レビューは画面の確認待ちで、全体は `blocked` のままです。依存先の記録が更新されたら、新しい結果を確認してからレビュー結果を再度記録します。`ready_for_review` は各報告が計画の条件を満たした状態です。最終的な受け入れと承認にはプロジェクトの手順に従います。

`board` は読み取り専用で、既定の出力形式は JSON です。日本語の表には `--format markdown --lang ja` を指定します。`--require-current` を付けると、作業が残っている場合は終了コード 1、入力が無効な場合は 2 になります。読み取り中にログが更新されると、自動で読み直します。更新が続く場合は、しばらく待って再実行してください。

長い作業では節目ごとに `--next` に次の作業と必要な承認を残します。実際の計画を指定したコマンドに `--usage` または `--token-budget 50000` を追加すると、計画に含まれるサブタスクの[ローカル実測値](./outcomes_ja.md)（`observed`）を計測元別に確認できます。未計測の項目は空欄です。予算との比較も計測元別に行います。警告が出てもモデルは停止しません。
