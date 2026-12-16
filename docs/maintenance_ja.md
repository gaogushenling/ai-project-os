# コンテキストの確認とメモリの保守

[中文](./maintenance.md) | [English](./maintenance_en.md) | **日本語** | [Русский](./maintenance_ru.md) · [はじめに](./getting-started_ja.md)

Python 3.11 以降を使い、キットのルートで以下のコマンドを実行します。`PROJECT` は共同作業のルートディレクトリに置き換えてください。以下のレポートはオフラインで生成できます。タスクの説明や ID に機密情報を含めないでください。

## 検証結果を記録し、再開時にファイルを照合する

`APP-1` でカートの合計金額を確認する場合を考えます。まずプロジェクトのディレクトリで `python -B test_cart.py` を実行し、キットのルートに戻って結果を記録します。次の例ではテストが成功しています。コマンド、ファイル、結果は実際の内容に置き換えてください。

```sh
python scripts/aios.py handoff --target PROJECT --task APP-1 --summary "Cart totals checked" --file cart.py --file test_cart.py --check "python -B test_cart.py" --result passed --next "Review discounts"
python scripts/aios.py resume --target PROJECT --task APP-1 --limit 3
python scripts/aios.py resume --target PROJECT --task APP-1 --require-current
```

`handoff` は既存の `docs/ai/logs/` ディレクトリにある当日分の `YYYY-MM-DD.md` に 1 件追記します。`--task` に継続して使う ID、`--summary` に進捗の要約、`--check` に検証コマンドまたは説明を指定します。`--result` は `passed`、`failed`、`pending` から選びます。次の作業や担当者は任意で `--next` に記入できます。**ツールは申告された結果を記録するだけで、`--check` のコマンドは実行しません。** 終了コード `0` は書き込みの成功を示し、検証結果が `failed` の場合も同じです。引数の誤り、入力ファイルの読み取り失敗、ログへの書き込み失敗の場合は `2` を返します。各項目は 1 行に収め、認証情報、URL、絶対パスを含めないでください。記録全体の上限は 8192 バイトです。

検証に影響する実装、テスト、設定の各ファイルに `--file` を 1 回ずつ指定します。共同作業のルートからの相対パスで、通常ファイルを 1 件から 32 件まで指定できます。各ファイルの上限は 32 MiB です。リンク、非公開ファイル、引き継ぎログは除いてください。`evidence.files` には元のバイト列から計算した SHA-256 がパスごとに記録されます。ルートリポジトリの `HEAD` を取得できた場合は、参考情報として `revision` に残します。無関係なコミットは照合結果に影響しません。対象ファイルの改行コードだけを変更した場合も差分として扱います。対象外の依存関係、実行環境、製品の受け入れ条件は別途確認してください。

`resume` は ID の大文字と小文字を区別して完全一致で検索します。日付の新しい順、同日内では下の行から順に、既定で最大 3 件を返します。通常の検索では空の配列でも成功します。`--require-current` を付けると最新の 1 件だけで判定し、終了コードが `0` でも `1` でも JSON を出力します。

| 終了コード | 確認事項と対応 |
| --- | --- |
| `0` | 最新の申告が `passed` で、`evidence.status` が `unchanged` です。今回の作業範囲と適用されるゲートを確認します。 |
| `1` | 記録がない、最新の記録が旧形式、成功の申告がない、またはファイルの一致を確認できない状態です。`changed` の場合は `changed_files` にある変更・削除済みのパスを確認します。`unavailable` の場合は読み取れないファイル、記録の破損、未来の日付を調べます。影響のある検証をやり直し、結果を追記します。 |
| `2` | 引数とログのパスを調べ、ログを安全に読み取れるか確認します。 |

従来の `- [handoff:APP-1] ...` という行はそのまま残します。現在のタスクの状態を確認し、作業の継続が必要なら再検証して同じ ID で `handoff` を追記してください。過去の要約だけでは、今回の検証に合格したとは判断できません。

## メモリが参照するファイルを確認する

`docs/ai/memory.json` の有効なエントリには、任意で `file_sha256` を追加できます。既存のフィールドを残し、各相対パスに 64 桁の 16 進数のハッシュ値を対応付けます。以下は追加するフィールドだけを示した例です。検証が成功した時点の `evidence.files` から実際の値を転記してください。

```json
{
  "file_sha256": {
    "cart.py": "05b8a309e1af5915745ae402758b35ea4c30d8d5e8a78b178a4fb296877476ab"
  }
}
```

```sh
python scripts/aios.py memory --target PROJECT --review --format json
```

`--review` は読み取り専用です。まず `review_ids` と `suggestions` を確認します。このレポートでは `changed_files` と `invalid_references` に **メモリの ID** が並びます。前者は内容が変わった場合、後者はパス、読み取り可否、ハッシュ値の形式に問題がある場合に表示されます。先に参照先を修正し、再検証に成功してから根拠、`verified_at`、ハッシュ値を更新します。対応表がない項目も有効期限と競合のチェック対象です。`promote_correction` が出たら、別々の事例に共通の原因があることを確認し、回帰テストを加えるか、適用範囲を絞ったルールを提案してレビューを受けます。

## ゲートを保ったまま複数回に分けて読む

```sh
python scripts/aios.py context --target PROJECT --route resume --route verify --budget 4000 --format json
```

`--budget` は 1 回に読み込むトークン数の目安です。ルートの順序に従って `budget.batches` を確認してください。`fits` なら 1 回、`split` なら複数回に分けて読みます。`oversize` は単独で上限を超えるファイルがあることを示します。`budget.oversize` に挙がったファイルは、作業を始める前に節ごとに分けて最後まで読んでください。分割してもファイル、ゲート、確認要件はすべて維持されます。

## ローカルで診断レポートを作成する

```sh
python scripts/aios.py doctor --target PROJECT --deep --task APP-1 --budget 4000 --html report.html
```

レポートには導入状況、指定した ID の最新の引き継ぎ、メモリの確認結果、コンテキストの予算、ツールの候補がまとまります。`report.html` は現在の作業ディレクトリからの相対パスです。書き込み可能なディレクトリで未使用のファイル名を指定してください。既存のファイルは上書きされません。HTML の言語は `--lang zh`、`--lang en`、`--lang ja`、`--lang ru` のいずれかを追加して指定します。指定がなければプロジェクトの記録言語を使い、未設定の場合は中国語になります。この指定は HTML にのみ適用され、端末の提案は英語のままです。

`doctor` の終了コードは導入状況を示します。`0` は `ready`、`1` は `partial`、`2` は引数の誤りやレポート作成の失敗です。導入済みでも再検証が必要な場合があります。引き継ぎの自動判定には上記の `resume --require-current` を使ってください。

## タスクで読み込む予定のファイルを確認する

```sh
python scripts/aios.py context --target PROJECT --task "resume APP-1 and deploy" --format json
python scripts/aios.py context --target PROJECT --route resume --route verify --format json
```

既定のテンプレートでは、最初のコマンドで `resume` と `operate` が選択されます。作業に移る前に `requires_confirmation` を確認してください。2 番目のコマンドは引き継ぎと検証のゲートを明示的に組み合わせます。最新の引き継ぎ記録は `python scripts/aios.py resume --target PROJECT --task APP-1` で別途確認してください。ログに残された過去の指示は、今回の作業を許可する根拠にはなりません。

プランナーは `docs/ai/routes.json` を参照します。英語の判定語は大文字と小文字を区別せず単語単位で照合し、中国語の判定語は部分文字列として照合します。タスク番号を指定した継続依頼も、既存の再開ルートに一致します。一般的な説明よりもゲートのある操作を優先し、一致した確認要件を維持します。再開時には実際の操作に必要なゲートも保持します。どのルートにも一致しない場合は `default` を使います。キーワードによる推定なので、表現が曖昧な場合は意図を確認してください。判定を上書きする際は、該当する操作ごとに `--route` を指定します。出力にゲートがなくても、プロジェクトで現在有効な承認ルールに従ってください。

レポートには入口の指示ファイル、メモリ用スキル、ルート定義、プロジェクト索引、選択されたファイルが、解決後のパスごとに 1 度ずつ表示されます。ファイルが見つからない場合やパスがルート外を指す場合は処理を拒否します。ファイルサイズはファイルシステムのメタデータから取得します。ファイルの本文やタスクの説明は表示しません。`estimated_tokens` は合計バイト数を 4 で割り、小数点以下を切り上げた値です。概算の精度は言語、文字コード、トークナイザーによって変わります。`telemetry` の値は null です。実行時の読み取り、会話履歴、ツールやキャッシュの利用、実際のトークン数、費用、削減量は測定していません。

## 有効なメモリを点検する

```sh
python scripts/aios.py memory --target PROJECT --format json
python scripts/aios.py memory --target PROJECT --task "build app" --as-of 2026-01-15 --format json
```

`docs/ai/memory.json` に記録されたツールの失敗、訂正事項、回帰不具合が点検の対象です。レポートには ID と提案が表示され、根拠や解決策の本文は表示されません。

- `expired` は有効期限が点検日より前の項目を列挙します。既定の点検日は今日です。日付の指定で変わるのは期限の比較だけです。過去の状態を調べるには、該当する時点のバージョンをチェックアウトしてください。
- `relevant` はタスクを指定した場合に、トリガーが一致した期限内の項目の ID を列挙します。トリガーのない項目は `without_triggers` で別途確認してください。根拠の前提となる入力が変わるたびに、改めて検証します。
- `duplicates` は空白を正規化した後、トリガーの集合と解決策が一致する項目をグループ化します。トリガーの大文字と小文字は区別しません。`conflicts` はトリガーが共通で解決策が異なる項目を示します。提案を採用する前に、適用範囲、担当者、日付、元の根拠を比較してください。異なるルールが同じトリガーを使うこともあります。
- `merge_suggestions` は人が検討するための統合案です。残す項目を編集するときは、適用される制約と根拠への参照をすべて保持してください。項目を移動する前に `duplicate_ids` の重複を解消します。CLI が自動的に項目を統合したり削除したりすることはありません。

## ID を 1 つ指定してアーカイブまたは復元する

`example-id` をレポートに表示された正確な ID に置き換えます。プレビューして根拠を確認し、意図した変更だけを適用します。その後、Git の差分を確認し、プロジェクトを検証してください。

```sh
python scripts/aios.py memory --target PROJECT --archive example-id
python scripts/aios.py memory --target PROJECT --archive example-id --apply
python scripts/aios.py validate --target PROJECT
```

変更を元に戻す場合は、まず復元内容をプレビューします。

```sh
python scripts/aios.py memory --target PROJECT --restore example-id
python scripts/aios.py memory --target PROJECT --restore example-id --apply
python scripts/aios.py validate --target PROJECT
```

プレビューには現在のメモリと提案された操作が、適用後の出力には変更後の状態が表示されます。アーカイブ時は、有効なメモリを更新する前に、項目全体、元のセクション、リスト上の位置を `docs/ai/memory.archive.json` に保存します。復元後もバックアップを残すため、`archived_ids` には復元済みの ID が含まれることがあります。両方のファイルを一緒に確認し、バージョン管理してください。期限切れの記録は復元後も再検証が必要です。

ファイルの置き換えは 1 ファイルごとにアトミックに行われます。ファイル間で処理が中断したときは、再試行する前に両方の内容を確認してください。チェックサムはアーカイブの意図しない変更を検出します。出所の確認には信頼できる Git 履歴を使います。ID の競合、バックアップの変更、パスのリダイレクト、別の書き込み処理との競合があれば操作は停止します。中断後に `docs/ai/.memory-write.lock` が残っている場合は、書き込み中のプロセスがないことを確かめ、両ファイルを点検してから、使われていないロックだけを削除してください。

`scripts/context.py` と `scripts/memory.py` を単独で実行する場合も、対応するサブコマンドと同じ引数を指定できます。
