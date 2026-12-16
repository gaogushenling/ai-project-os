# AI Project OS

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md)

**前のセッションではテストに合格。その後、コードを変更してまだコミットしていません。次のセッションで、再テストが必要だと気づけますか？**

AI Project OS は、プロジェクトのルール、検証コマンド、タスクの引き継ぎ記録を Git リポジトリに残します。担当者が交代しても、Codex から Claude Code や Cursor に切り替えても、前回の検証後にどのファイルが変わったかを確認できます。

[6 つの変更を試す](https://gaogushenling.github.io/ai-project-os/ja/) · [AI に引き継ぎを読んでもらう](https://gaogushenling.github.io/ai-project-os/ja/read-handoff/) · [子リポジトリから Codex と Copilot に何が見えるか](./examples/cases/README_ja.md)

## オフラインで引き継ぎを試す

6 ドルの商品を 3 個買うと合計は 18 ドルです。テストに合格した後、掛け算を足し算に変えてみます。コミットは同じなのに、カートの合計は 9 ドルになりました。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py benchmark
```

Git と Python 3.11 以上が必要です。一時リポジトリでオフライン実行でき、モデルもキーも不要です。

[ai-project-os-3.4.0.zip][kit-zip] を展開し、展開先のフォルダーで `python scripts/aios.py benchmark` を実行します。

| 変更内容 | 再テスト結果 | 記録したファイルの照合 |
| --- | --- | --- |
| 説明文だけを編集 | 成功 | 変更なし |
| 計算式を変更し、未コミットのままにする | 失敗 | `cart.py` に変更あり。再テストが必要 |
| 計算式を元に戻し、期待値だけを 19 に変更 | 失敗 | `test_cart.py` に変更あり。再テストが必要 |

**6 通りの状態で、前回の合格記録をそのまま使うと誤判定は 3 件、ファイルを照合すると 0 件でした。** この例では毎回テストを実行しています。実際の引き継ぎで照合するのは登録したファイルだけです。依存関係や実行環境の変化は別途確認してください。

`python scripts/aios.py demo` で、[3 つの導入例](./examples/README_ja.md) が `partial` から `ready` に変わり、別のプロセスが `DEMO-7` を取得することを確認できます。 [動かなかった場合の報告](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md)

[不具合発生時のレポート](./examples/reports/cart-ja.png) · [このリポジトリの 4 つのコミットで過剰な再確認を再現](./examples/history/README_ja.md)

[![カートの不具合とファイル照合を 25 秒で再現](./docs/site/cart.gif)](https://gaogushenling.github.io/ai-project-os/ja/#home)

<details>
<summary>初期化せずに自分のファイルで試す</summary>

キットのルートで実行し、Enter を押すと unchanged と表示されます。自分のファイルで試すには、. をプロジェクトのルートに、README.md を相対パスに置き換えます。編集を保存してから Enter を押すと changed_files で差分を確認できます。

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang ja
```

指定したファイルだけを読みます。ログの書き込みやテスト実行はありません。環境と依存関係は別途確認してください。 [セッションをまたいでファイルを比較する](./docs/getting-started_ja.md#snapshot)

</details>

## 自分のプロジェクトに導入する

**既存の AGENTS.md はそのまま使えます。** ルールに加えて、個々のタスクで実際に何を検証したかを記録します。AI からこのツールと対象プロジェクトの両方を参照できる状態にして、次の文章を渡してください。

> このプロジェクトに AI Project OS を導入してください。まず既存のルールと Git の管理範囲を読み取り専用で調べてください。私もプロジェクトも記録言語を指定していない場合は、最初に「ログ、メモリ、引き継ぎにはどの言語を使いますか？ 中国語（既定）、英語、日本語、ロシア語から選べます」と聞き、回答を待ってから書き込んでください。変更予定を示し、元のルールを保ったまま、許可された範囲で作業してください。最後に診断と実際のタスク一件で結果を確認してください。

[導入ガイド](./docs/getting-started_ja.md) · [スキルを導入済みの方へ](./docs/getting-started_ja.md#project-skill) · [複数のクライアントで記録を共有する](./docs/tools_ja.md)

<details>
<summary>変更内容を確認してから手動で導入する</summary>

単体キットのルートで読み取り専用の確認を行います。各コマンドの `../notes` を確認済みのプロジェクトのルートに置き換えてください。

```sh
python scripts/aios.py detect --target ../notes
```

`detect` が失敗したら、先にパスを確認します。初回は記録言語を選び、プレビューで絶対パスとファイル一覧を確認します。`yes` で書き込み、何も入力せずに Enter を押すとキャンセルします。

```sh
python scripts/aios.py init --target ../notes --interactive
```

対話モードでは書き込みを承認すると自動でチェックし、選択した言語で次の作業を案内します。設定を更新した後に `doctor` を再実行してください。

```sh
python scripts/aios.py doctor --target ../notes
```

`partial` が出たら、コマンド、作業ディレクトリ、読み込み元を確認します。プロジェクトの手順に従って共有ファイルをレビューしてコミットし、再度チェックしてください。`ready` はローカルファイルと Git の確認に合格したことを示します。

</details>

## 既存のルールやメモリとの使い分け

| 仕組み | 確認したいこと | カートの例 |
| --- | --- | --- |
| AGENTS.md | どんなルールがあるか | 作業完了前に実行するテストを指定します。 |
| 会話の記憶 | なぜそうしたか | 議論の背景を残します。共有範囲はクライアントによります。 |
| Skill | どう進めるか | 合計金額の不具合調査の手順を再利用します。 |
| AI Project OS | 前回の検証対象は何か | `cart.py` と `test_cart.py` を照合し、再テストが必要な変更を示します。 |

## 初めての引き継ぎ

[プロジェクト内のスキルを使う場合はプロジェクトのルートから引き継ぐ](https://gaogushenling.github.io/ai-project-os/ja/first-handoff/skill/)

単体キットのルートで実行し、すべての `../notes` を初期化済みのプロジェクトのルートに置き換えます。要約はそのまま保存されるので、記録言語に合った README を使います。

まず読み取り専用で番号を確認します。最上位の `status` が `missing` の場合のみ進みます。記録があれば、全コマンドと依頼文の番号を統一して変え、再確認します。

```sh
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

書き込みが許可されていれば、確認待ちの記録を追加して読み返します。

```sh
python scripts/aios.py handoff --target ../notes --task LANG-1 --summary "プロジェクトの記録言語を確認" --file docs/ai/project.json --check record_language --result pending
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

ファイルが変わっていなければ `pending` と表示されます。対象プロジェクトの新しいセッションで依頼します。

> LANG-1 を再開してください。最新の引き継ぎと docs/ai/project.json を読み、record_language、根拠、未確認の点を教えてください。ファイルの変更やログ内のコマンドの実行はしないでください。

[結果の確認へ](https://gaogushenling.github.io/ai-project-os/ja/first-handoff/) · `handoff` は報告された結果と選択したファイルのハッシュ値を記録します。テストは実行しません。`resume --require-current` は最新の記録と照合します。[初めての引き継ぎ](./docs/maintenance_ja.md) · [ツール間の連携仕様](./docs/protocol_ja.md)

## さらに試す

- **コミットが変わるたびに全項目の再確認が必要ですか？** `python scripts/aios.py case-study` で本リポジトリの履歴を再現できます。9 件の判定で、コミットだけを見ると不要な再確認が 6 件、ファイルを照合すると 1 件でした。2 項目が同じファイルに含まれていたためです。 Git の完全なクローンが必要です。
- **レポートを共有したい場合** は `python scripts/aios.py benchmark --html cart.html --lang ja` を実行し、生成したファイルをブラウザーで開きます。保存先には未使用のファイル名を指定してください。

[導入時の問題](./docs/adoption_ja.md) · [複数リポジトリ](./docs/workspace_ja.md) · [更新と切り戻し](./docs/upgrade_ja.md) · [スキルと MCP サーバー](./references/recommended-integrations_ja.md)

[検証計画](./docs/feedback_ja.md) · [検証の記録](./docs/checks_ja.md) · [効果測定](./docs/outcomes_ja.md) · [振り返り](./docs/review_ja.md) · [変更履歴](./CHANGELOG_ja.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 以上 · 基本機能は標準ライブラリのみ · [Apache-2.0](./LICENSE) · v3.4.0

## このプロジェクトの目的

利用する AI や IDE は開発者ごとに異なります。AI Project OS は、どの環境でも同じプロジェクト情報、過去の訂正、導入済みツールの権限と制約、検証結果を確認できるようにします。

同じ製品に属する複数のリポジトリで、親ディレクトリの設定を共有できます。各リポジトリのルールと Git 履歴は独立したままです。初期化では 8 個の基本ファイルを生成し、除外設定を補います。`--force` を付けてもプロジェクトのデータ、ルート、ログは保持されます。独自に編集したプロトコルを更新する際は、先に `upgrade` でプレビューしてください。

<details>
<summary>任意の連携機能と検証範囲</summary>

`references/recommended-integrations.json` ではソースリポジトリごとに 1 件を掲載しています。推奨ツールが自動でインストールされたり有効化されたりすることはありません。ソース、ライセンス、対象パスを確認してください。プロジェクト内の既定の保存先は Skill が `.agents/skills`、MCP 設定が `.codex/config.toml` です。

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

検証ツールは導入した Skill と管理対象の設定をマニフェスト、ロックファイルと照合します。機密情報の検出にはヒューリスティックを用います。実行権限、クライアントでの読み込み、稼働状況、製品の受け入れ結果は個別に検証してください。

</details>

Claude Code または Cursor で試しましたか？ A と B で勧められた手順を [#1](https://github.com/gaogushenling/ai-project-os/issues/1) にお寄せください。コメントは公開されます。会話の原文は載せないでください。

実際に引き継ぎを試したら、使用したツールと次のセッションで見落とした点を [Issues](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md) でお知らせください。非公開情報は含めないでください。

[貢献とフィードバック](./CONTRIBUTING_ja.md)

## コミュニティ

[LINUX DO](https://linux.do) でプロジェクトを紹介しています。

## スター数の推移

<a href="https://www.star-history.com/?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&theme=dark&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <img alt="スター数の推移" src="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
  </picture>
</a>

## ライセンス

Apache-2.0

[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
