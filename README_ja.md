# AI Project OS

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md)

AI Project OS を使うと、Codex、Claude Code、Cursor でプロジェクトのルールと作業記録を共有できます。ファイルのひな形とコマンドラインツールを使って、コードと一緒に Git で管理します。

決まりごとが少しあるだけなら、`AGENTS.md` で十分です。開発が長引くと、古い処理をあえて残した理由や、前の調査でどこまで試したかを、過去のチャットから探すのに時間がかかります。

作業を終える前に AI に進捗を記録してもらい、内容を確認してからコミットします。次回は別のツールでも、タスク番号を伝えて作業を再開できます。

## 自分のプロジェクトで試す

GitHub にアクセスできるコーディング支援ツールでプロジェクトを開き、次のように依頼します。

> https://github.com/gaogushenling/ai-project-os の導入ガイドを読んで、このプロジェクトを調べてください。今ある資料で使えるものと、追加や変更が必要なファイルを教えてください。ファイルはまだ変更しないでください。

導入する場合は[記録の言語を選び、コマンドを確認します](./docs/getting-started_ja.md)。[ツールごとの設定](./docs/tools_ja.md)が済んだら、あとは普段どおりに作業を依頼できます。

<details>
<summary>一時リポジトリで試す</summary>

Git と Python 3.11 以上が必要です。ダウンロード後はオフラインで動きます。モデルや API キーは不要です。

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

[ai-project-os-3.4.0.zip をダウンロード][kit-zip]しても構いません。展開して `scripts/aios.py` のあるディレクトリに移動し、上の最後の 1 行を実行します。

[3 つのサンプルプロジェクト](./examples/README_ja.md)に作業記録を残し、別のプロセスで `DEMO-7` を取り出します。どの例でも `partial` から `ready` に変わります。[問題を報告する](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md)

`python scripts/aios.py benchmark` で一時リポジトリの買い物かごのテストを再実行できます。テスト後にファイルを変更した例は[オンラインデモ](https://gaogushenling.github.io/ai-project-os/ja/)と[レポートの見本](./examples/reports/cart-ja.png)で確認できます。保存するには、未使用のファイル名で `python scripts/aios.py benchmark --html cart.html --lang ja` を実行します。

履歴をすべて取得したクローンでは、`python scripts/aios.py case-study` で[このリポジトリのコミット](./examples/history/README_ja.md)を使った比較もできます。

</details>

<details>
<summary>手動で導入し、設定を確認する</summary>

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

## 普段の使い方

既存の `AGENTS.md` はそのまま使えます。設定後は作業に応じて、AI が `docs/ai/` 内の資料を参照します。以下のリンクからひな形を確認できます。

- [プロジェクト設定](./assets/project-os/docs/ai/project.json)には、各リポジトリの役割とテストを実行するディレクトリを書きます。
- [修正の記録](./assets/project-os/docs/ai/memory.json)には、何が原因で、どう直したか、その根拠を残します。
- [作業ログ](./assets/project-os/docs/ai/logs/)ではタスクごとに進捗を追えます。再開時には、前回のテストで記録したファイルのうち、どれが変更されたかを確認できます。

フロントエンドとバックエンドで Git リポジトリが分かれていても、[親ワークスペース](./docs/workspace_ja.md)に共通のルールを置けます。コミットはこれまでどおり各リポジトリで行います。子リポジトリだけを開くと、[親のルールを読み込めない場合があります](./examples/cases/README_ja.md)。

<details>
<summary>次のセッションに作業を引き継ぐ</summary>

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

[受け入れの計画](./docs/feedback_ja.md) · [テスト結果の記録](./docs/checks_ja.md) · [効果の測定](./docs/outcomes_ja.md) · [期間ごとの比較](./docs/review_ja.md)

</details>

<details>
<summary>テスト後に変更されたファイルを確認する</summary>

キットのルートで次のコマンドを実行します。そのまま Enter を押すと `unchanged` と表示されます。ファイルを編集して保存してから Enter を押すと、`changed_files` で変更を確認できます。

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang ja
```

指定したファイルだけを読みます。ログの書き込みやテスト実行はありません。環境と依存関係は別途確認してください。 [セッションをまたいでファイルを比較する](./docs/getting-started_ja.md#snapshot)

</details>

<details>
<summary>プロジェクトで使う Skill と MCP Server を選ぶ</summary>

[ツール一覧](./references/recommended-integrations_ja.md)

`references/recommended-integrations.json` ではソースリポジトリごとに 1 件を掲載しています。推奨ツールが自動でインストールされたり有効化されたりすることはありません。ソース、ライセンス、対象パスを確認してください。プロジェクト内の既定の保存先は Skill が `.agents/skills`、MCP 設定が `.codex/config.toml` です。

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

検証ツールは導入した Skill と管理対象の設定をマニフェスト、ロックファイルと照合します。機密情報の検出にはヒューリスティックを用います。実行権限、クライアントでの読み込み、稼働状況、製品の受け入れ結果は個別に検証してください。

</details>

[導入時のトラブル](./docs/adoption_ja.md) · [更新と復元](./docs/upgrade_ja.md) · [変更履歴](./CHANGELOG_ja.md) · [開発に参加する](./CONTRIBUTING_ja.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 以上 · 基本機能は標準ライブラリのみ · [Apache-2.0](./LICENSE) · v3.4.0

## コミュニティ

新しいセッションで AI が見落としたことがあれば[お知らせください](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md)。[公開サンプル 2 件](https://gaogushenling.github.io/ai-project-os/ja/read-handoff/)を AI に読ませて、どんな作業を提案されたかを [#1](https://github.com/gaogushenling/ai-project-os/issues/1) に書き込むこともできます。非公開の会話は貼らないでください。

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
