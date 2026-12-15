# コンテキストの確認とメモリの保守

[中文](./maintenance.md) | [English](./maintenance_en.md) | **日本語** | [Русский](./maintenance_ru.md) · [はじめに](./getting-started_ja.md)

Python 3.11 以降を使い、キットのルートで以下のコマンドを実行します。`PROJECT` は共同作業のルートディレクトリに置き換えてください。どちらのレポートもオフラインで生成できます。タスクの説明や ID に機密情報を含めないでください。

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
