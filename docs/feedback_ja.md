# 変更に応じた検査計画と再検証

[中文](./feedback.md) | [English](./feedback_en.md) | **日本語** | [Русский](./feedback_ru.md)

架空の修正例で、一つの検査は回復し、もう一つは合格後に失敗します。新しい `feedback.html` で次の行動を確認します。プロジェクトの記録は変更しません。

```sh
python scripts/aios.py plan --demo
python scripts/aios.py feedback --demo --html feedback.html --lang ja
```

実際の変更では `plan --target . --task CART-7 --staged` でステージ済みの差分を確認します。`--base` に完全なコミット ID を指定すると HEAD までの確定分を対象にします。[入力例](../examples/plan.json) も参照してください。修正には `--action fix` を、必要に応じて `--risk boundary` を追加します。独立可能な作業だけに `--independent` を使います。既存の検査、第三者レビュー、承認は維持します。

Relay v1 のプロジェクトでは対象、タスク、操作を実際の値に置き換えます。変更対象、テストと依存関係が引き継ぎに含まれるか確認し、欠落や変更があれば先に再検証します。

```sh
python scripts/aios.py feedback --target . --task CART-7 --route verify --action fix
```

1. 検査条件と `bind` を確認します。引き継ぎ、文脈、Git 状態、リスクを含み、単独の `plan_sha256` とは範囲が異なります。
2. `capture --target . --task CART-7 --check focused --bind HASH --run --apply -- PROGRAM ARGS` の ID、ハッシュ、プログラム、引数を承認済みの値に置き換え、各検査を記録します。利用者権限で実行し、タイムアウト時に終了するのは直接の子プロセスだけです。人による承認やレビューも必要です。
3. 同じ条件で `feedback` を再実行します。`--strict` では未解決なら 1、不正入力や書き込み中なら 2 です。`--html` で未使用のファイル名を指定するとオフラインで確認できます。

事前条件があれば `--preflight-stdin --scope store linux test < examples/preflight.json` を使い、独自に指定した対象と当日の UTC 日付で実測値を入力します。未指定は区別され、古い証拠や範囲の欠落時には再確認します。引き継ぎの対象と手元の記録のみを扱います。未コミットの変更を確認してください。`verified` は記録の照合結果です。検査の十分性や公開の承認は別に確認します。

入力の一致数は、引き継ぎ時とファイルのダイジェストが一致した件数です。`observed_result` は現在の条件に対応する直近の実行結果です。作業ツリーに変更がある場合、コマンドが成功しても `state` は `pending` のままです。変更内容を確認してください。計画外の検査も含め、失敗すると作業を止めます。条件が変わると古い結果は非表示になります。宣言済みの全リポジトリは `workspace` で確認できます。
