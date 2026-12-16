# AI Project OS

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md)

**新しいセッションで、前回の続きから。** プロジェクトのルール、テストコマンド、引き継ぎの根拠を Git に残します。次の開発者や AI は、どこまで完了し、何を確認すべきかを元の記録からたどれます。

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 以上 · 基本機能は標準ライブラリのみ · [Apache-2.0](./LICENSE)

[導入ガイド](./docs/getting-started_ja.md) · [3 つの実例](./examples/README_ja.md) · [クライアントの設定](./docs/tools_ja.md) · [リリースノート](./CHANGELOG_ja.md) · [引き継ぎ仕様 v1](./docs/protocol_ja.md) · [実際のプロジェクトでの検証](./examples/history/README_ja.md)

[長文の検索、ファイルの所属確認、既存ロックの移行](./docs/workspace_ja.md) · [実際の作業結果を測定する](./docs/outcomes_ja.md) · [2 期間の結果を比較する](./docs/review_ja.md) · v3.1.0

## オフラインで引き継ぎを試す

必要なのは Git と Python だけです。クローン後のデモは一時ディレクトリで動作し、モデルも API キーも使いません。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

| シナリオ | 確認したいこと | 成功の目安 |
| --- | --- | --- |
| 単一リポジトリ | 別の環境でクローンしたときもルールを参照できるか | 共有ファイルを Git の履歴で確認できる |
| 複数リポジトリ | API と Web クライアントで設定を共有できるか | 親のインデックスに子のコードや Git リンクが含まれない |
| 既存プロジェクト | 以前からある独自ルールを保持できるか | 参照漏れを検出し、元のバイト列を維持して参照を追加できる |

3 行すべてで `partial -> ready` と表示されることを確認してください。デモは別プロセスで似た番号の記録から `DEMO-7` だけを取り出し、作業再開時にも検証条件が適用されることを確かめます。[検証項目と実際の作業での比較方法](./examples/README_ja.md)

**前のセッションで成功したテスト結果を、今も使えますか？** 一時リポジトリでカートのテストを実行し、文書、計算処理、テストを順に変更します。`cart.html` を開くと、連携設定に問題がなくても再検証が必要になる例を確認できます。

```sh
python scripts/aios.py benchmark --html cart.html
```

既定の言語は中国語です。日本語は `--lang ja`、英語は `--lang en`、ロシア語は `--lang ru` を指定します。新しいファイル名を使ってください。テストを実行するのはこのデモだけです。引き継ぎは申告した結果と選択したファイルのハッシュを記録します。

<details>
<summary>不具合を再現した時点のレポートを見る</summary>

![不具合を再現した時点のレポートを見る](./examples/reports/cart-ja.png)

</details>

`python scripts/aios.py demo --packet` で一時プロジェクトの引き継ぎデータを生成できます。`relay` は直近の確認結果、判断の理由、失敗した試み、次の作業、現在の確認条件をまとめて表示します。

[実行条件と初回判定の確認](./docs/checks_ja.md) · オフライン例で条件を確認し、承認済みテストの結果を記録します。

[変更に応じた検査計画と再検証](./docs/feedback_ja.md) · 最新の実行記録と入力から不足する検査を選びます。

## 2 期間の結果を比較する

実測で見つかった問題を一つ選び、検出できるテストを追加します。次の期間で同じ条件を使って変化を確認します。

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang ja
```

[作業結果の振り返り](./docs/review_ja.md)

## 自分のプロジェクトに導入する

このリポジトリと対象プロジェクトを AI に渡し、次の依頼文をコピーしてください。

> このプロジェクトに AI Project OS を導入してください。まず既存のルールと Git の管理範囲を読み取り専用で調べてください。私もプロジェクトも記録言語を指定していない場合は、最初に「ログ、メモリ、引き継ぎにはどの言語を使いますか？ 中国語（既定）、英語、日本語、ロシア語から選べます」と聞き、回答を待ってから書き込んでください。変更予定を示し、元のルールを保ったまま、許可された範囲で作業してください。最後に診断と実際のタスク一件で結果を確認してください。

手動で設定する場合はキットのルートで実行します。`../notes` は対象プロジェクトのルートに置き換えてください。最初の 2 コマンドは読み取り専用です。

```sh
python scripts/aios.py detect --target ../notes
python scripts/aios.py init --target ../notes --dry-run
```

対象範囲を確認したら、初期化して未完了の項目を調べます。

```sh
python scripts/aios.py init --target ../notes --interactive
python scripts/aios.py doctor --target ../notes
```

新規プロジェクトで `init --interactive` を実行すると、記録言語を選んでから変更予定を確認し、書き込みを承認できます。選択は `docs/ai/project.json` の `record_language` に保存され、次回からも使われます。スクリプトでは `--lang zh`、`--lang en`、`--lang ja`、`--lang ru` で指定できます。

初回は `partial` と表示されることがあります。`docs/ai/project.json` のコマンド、作業ディレクトリ、受け入れ条件と、指示ファイルからの参照を確認します。プロジェクトの手順に従って確認済みの共有ファイルをコミットし、再診断してください。`ready` はローカルファイルと Git の検査に合格した状態です。クライアントでも新しいセッションを開始し、テストコマンドとその根拠を答えられるか確かめてください。

## 日常の使い方

協働レイヤーのルートを開き、「APP-1 の作業を再開し、テスト結果と未完了の項目を教えてください」のように依頼します。次のコマンドで、記録を変更せずに確認できます。ルート選択には標準テンプレートにある英語のキーワードを使っています。

```sh
python scripts/aios.py relay --target ../notes --task APP-1 --route verify
python scripts/aios.py resume --target ../notes --task APP-1
python scripts/aios.py context --target ../notes --task "resume APP-1 and test"
python scripts/aios.py memory --target ../notes --review
python scripts/aios.py profile --target ../notes
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/aios.py upgrade --target ../notes --dry-run
```

`recommend` は依存関係、登録済みの機能、ロック情報をローカルで照合し、候補と代替手段を既定で最大 3 件提示します。前回の結果を使う前に[入力の記録と再検証の手順](./docs/maintenance_ja.md)をご覧ください。

| 目的 | ガイド |
| --- | --- |
| プロジェクト情報、コマンドの出典、設定漏れを確認する | [検出と診断](./docs/adoption_ja.md) |
| Codex、Claude Code、Cursor、GitHub Copilot で指示を共有する | [参照の追加とクライアントの確認](./docs/tools_ja.md) |
| 読み込み範囲を把握し、過去の訂正を保管・復元する | [コンテキストとメモリ](./docs/maintenance_ja.md) |
| 独自の変更を残してプロトコルを更新する | [アップグレード、競合、ロールバック](./docs/upgrade_ja.md) |
| 必要な Skill や MCP Server を選ぶ | [推奨ツールとライセンス](./references/recommended-integrations_ja.md) |

## このプロジェクトの目的

利用する AI や IDE は開発者ごとに異なります。AI Project OS は、どの環境でも同じプロジェクト情報、過去の訂正、導入済みツールの権限と制約、検証結果を確認できるようにします。

同じ製品に属する複数のリポジトリで、親ディレクトリの設定を共有できます。各リポジトリのルールと Git 履歴は独立したままです。初期化では 8 個の基本ファイルを生成し、除外設定を補います。`--force` を付けてもプロジェクトのデータ、ルート、ログは保持されます。独自に編集したプロトコルを更新する際は、先に `upgrade` でプレビューしてください。

<details>
<summary>任意の連携機能と検証範囲</summary>

`references/recommended-integrations.json` ではソースリポジトリごとに 1 件を掲載しています。推奨ツールが自動でインストールされたり有効化されたりすることはありません。ソース、ライセンス、対象パスを確認してください。プロジェクト内の既定の保存先は Skill が `.agents/skills`、MCP 設定が `.codex/config.toml` です。

```sh
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

検証ツールは導入した Skill と管理対象の設定をマニフェスト、ロックファイルと照合します。機密情報の検出にはヒューリスティックを用います。実行権限、クライアントでの読み込み、稼働状況、製品の受け入れ結果は個別に検証してください。

</details>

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
