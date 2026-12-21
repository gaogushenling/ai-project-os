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

<a id="flow"></a>

## ワークフローと手戻り

`feature`、`bugfix`、`refactor`、`review` から選び、出力を UTF-8 の JSON として保存します。ID、担当者、対象ファイル、成果物、確認条件を実際の内容に置き換えます。2 行目はサンプルを読み込みます。

`stages` は担当と利用予定の Skill、MCP を記述します。自動インストールや権限付与は行いません。`paused` を `true` にすると、その工程と依存先の後続作業が停止します。人が成果物を確認し、JSON の `review_key` を `reviewed` に `{"by":"reviewer","key":"実際の値"}` として記録します。入力、上流の記録、実測が変われば再確認します。公開権限はプロジェクトの規則に従います。

実測を必須にするには `--require-verified` を指定します。独自の Git フィルターやサブモジュールがある場合は、外部プログラムの起動を避けるため別途確認してください。

実測用のタスク ID の形式 `[A-Za-z0-9][A-Za-z0-9._-]{0,79}`

```sh
python scripts/aios.py flow --template bugfix
python scripts/aios.py flow --input examples/flow.json --target ../project --format markdown
```

<a id="trial"></a>

## ルールの比較と見直し

最初にサンプルで確認します。`learn` の提案を `proposal` に入れ、両方の版と SHA-256 を指定します。同じタスクと入力の独立した結果を対にして、初回合格、手戻り、計測値を記録します。履歴の再現 `replay`、実際の試用 `observed`、導入後の観察 `watch` を別に集計します。未計測の項目は分母に含めません。サンプルでは `demo` を `true` のまま使います。

実測 3 組以上で改善すると限定試用を提案します。合格から不合格への変化、手戻りの総数増加、比較できる所要時間、トークン、ツール呼び出し、費用のいずれかの合計が 20% を超えて増加した場合は警告します。導入後に悪化すれば切り戻しを提案します。判断前に出典と標本を確認してください。

再試行の上限を比べるには `pairs` を空にし、下の `retry_replay` を加え、`--target ../project` で履歴を読みます。`evidence` は過去の検査のハッシュ、`expected_pause` は別途判断した停止の要否です。誤停止と停止漏れを分けて表示します。候補のコードは実行しません。

```json
{"retry_replay":{"baseline_limit":3,"candidate_limit":2,"cases":[{"evidence":"<sha256>","expected_pause":false}]}}
```

```sh
python scripts/aios.py trial --input examples/trial.json --format markdown
```

<a id="dashboard"></a>

## ローカル作業画面

[作業画面を試す](https://gaogushenling.github.io/ai-project-os/ja/workbench/)

`workbench.html` をブラウザーで開き、タスクを選択します。既存のプロジェクトでは 2 行目で最近の引き継ぎを確認できます。計画がない場合、依存関係や実行の可否、権限を推測しません。3 行目のサンプルを自分の計画に置き換えると依存関係が表示されます。実測を必須にする場合は `--require-verified` を付けます。

`--html` を省くと JSON を出力します。既存の `docs/ai/knowledge-index.json` を使い、`--index` で切り替えられます。`--trial` はルールの比較用です。出力にはプロジェクトの内容が含まれるため、毎回別名でリポジトリの外に保存します。

連携では最後の `snapshot` の `digest` を保存し、次回 `--since` に渡します。変更時には `task_ref` をキーに全体を置き換えます。変更がなければイベントは空です。照会の間の一時的な変化は記録されません。ハッシュは関連付けが可能なため、プロジェクトごとに管理してください。タスク ID、パス、本文は既定では省略します。許可された短い ID は `--include-ids` で指定できます。メッセージ送信や操作は行いません。

```sh
python scripts/aios.py dashboard --demo --html workbench.html
python scripts/aios.py dashboard --target ../project --recent 10 --worktrees --html ../recent.html
python scripts/aios.py dashboard --target ../project --plan examples/flow.json --html ../plan.html
python scripts/aios.py events --target ../project --plan examples/flow.json --format jsonl
```

厳密な検証では作業画面とイベントの両方に指定 `--require-verified`

タスクの分担と作業ツリーの確認には [Orca](https://github.com/stablyai/orca)、ルールの比較と観察には [LoopForge](https://github.com/Tencent/LoopForge) を参考にしました。どちらも必須ではありません。連携には利用者側で `events` の出力を読むアダプターを用意します。
