# AI Project OS

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md)

**コードには Git、AI には Project OS。**

AI Project OS は、開発ルールや設計の背景、不具合の対処法を Git で管理するための仕組みです。モデルやツール、セッションが変わっても、AI は同じ記録を参照して作業を続けられます。

[はじめに](#start) · [導入](#setup) · [共同作業](#workflow) · [テスト](#testing) · [コマンド](#cli-reference) · [作業画面を試す][desk]

| 主な機能 | できること |
| --- | --- |
| [知見の管理][notes] | 対処法を記録し、古くなった情報や重複、矛盾を見つける |
| [引き継ぎ][relay] | タスク番号から進捗、試した方法、次の作業を確認する |
| [再発防止][improve] | 繰り返すミスを見つけ、ルールやテストの追加を提案する |
| [構成の把握][profile] | 技術構成、ローカルの依存関係、テストコマンドの候補を調べる |
| [コンテキスト][notes] | 必要な箇所を探し、トークン数に合わせて読む範囲を分ける |
| [スキルの選定][catalog] | 作業と依存関係に合うスキルや代替手段を探す |
| [MCP 管理][catalog] | 設定と固定バージョンを照合し、機能の重複を確認する |
| [効果測定][outcomes] | 初回の合格率、ミスの再発件数、引き継ぎの判定精度を集計する |

既存の `AGENTS.md` をそのまま使えます。[Codex、Claude Code などの設定例][tools]

<a id="start"></a>

## はじめに

<details>
<summary>ローカルで試す · Git + Python 3.11+</summary>

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

Git と Python 3.11 以上が必要です。ダウンロード後はオフラインで動きます。モデルや API キーは不要です。

[ai-project-os-4.0.0.zip をダウンロード][kit-zip]しても構いません。展開して `scripts/aios.py` のあるディレクトリに移動し、上の最後の 1 行を実行します。

[3 つのサンプルプロジェクト](./examples/README_ja.md)に作業記録を残し、別のプロセスで `DEMO-7` を取り出します。どの例でも `partial` から `ready` に変わります。[問題を報告する](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md)

`python scripts/aios.py benchmark` で一時リポジトリの買い物かごのテストを再実行できます。テスト後にファイルを変更した例は[オンラインデモ](https://gaogushenling.github.io/ai-project-os/ja/)と[レポートの見本](./examples/reports/cart-ja.png)で確認できます。保存するには、未使用のファイル名で `python scripts/aios.py benchmark --html cart.html --lang ja` を実行します。

履歴をすべて取得したクローンでは、`python scripts/aios.py case-study` で[このリポジトリのコミット](./examples/history/README_ja.md)を使った比較もできます。

</details>

GitHub にアクセスできるツールでプロジェクトを開き、次のように依頼します。

> https://github.com/gaogushenling/ai-project-os を参考に、このプロジェクトでそのまま使えるファイルと、追加や変更が必要なファイルを教えてください。まだ変更しないでください。

[導入ガイド](./docs/getting-started_ja.md)

AI がプロジェクトのファイルを読める環境で使います。ツールを切り替えたら、ルールや記録を参照できるか確認してください。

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

コードと同じように、プロジェクトの知見も Git で管理できます。チームで蓄積・共有した知見を、次の開発者に引き継げます。

| 調べたいこと | `docs/ai/` 内の参照先 |
| --- | --- |
| リポジトリの役割とコマンド | [project.json](./assets/project-os/docs/ai/project.json) |
| エラーの原因と修正方法 | [memory.json](./assets/project-os/docs/ai/memory.json) |
| タスクの進捗とテスト結果 | [logs/](./assets/project-os/docs/ai/logs/) |

たとえば、注文がないときに API が `null` を返すと、旧版のクライアントでエラーが起きるとします。`[]` を返すように修正したら、その理由と対処法を `memory.json` に記録します。内容を確認してコードと一緒にコミットします。

次に別の AI で注文 API を変更するときは、こう聞いてみてください。

> プロジェクトのルールと注文 API の修正記録を読んでください。注文がないときに返すべき値とその理由を、参照した記録とともに教えてください。コードはまだ変更しないでください。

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

<a id="setup"></a>

## 導入と保守

| 作業 | できること |
| --- | --- |
| [初期設定](./docs/getting-started_ja.md) | 書き込む前に変更対象のファイルを確認する |
| [記録言語](./docs/getting-started_ja.md) | ログや引き継ぎの言語を中国語、英語、日本語、ロシア語から選ぶ |
| [導入の点検](./docs/adoption_ja.md) | 指示ファイル、設定、Git のコミットに不足がないか調べる |
| [ツールの切り替え](./docs/tools_ja.md) | Codex、Claude Code、Cursor、GitHub Copilot で同じルールを共有する |
| [複数リポジトリ](./docs/workspace_ja.md) | ファイルの所属先とテストの実行場所を確認する |
| [ツールの導入](./references/recommended-integrations_ja.md) | 選んだツールだけを導入し、入手元とバージョンを記録する |
| [環境間の照合](./docs/workspace_ja.md) | Windows と Linux の改行の違いを考慮して Skill の内容を照合する |
| [記録の整理](./docs/maintenance_ja.md) | 根拠を残したまま、番号を指定して記録を保管・復元する |
| [更新と復元](./docs/upgrade_ja.md) | テンプレートの差分を確認し、記録を残したまま更新する。必要ならバックアップから戻す |

複数のリポジトリを使う場合は[親ワークスペース](./docs/workspace_ja.md)を開きます。子リポジトリだけを開くと、[親のルールを読み込めない場合があります](./examples/cases/README_ja.md)。

<a id="workflow"></a>

## AI との作業

| プロジェクトの方針 | AI に求めること |
| --- | --- |
| [目標の確認](./SKILL_ja.md) | 利用者が求める結果から変更範囲、失敗時の挙動、確認方法を決める |
| [作業の分担](./docs/feedback_ja.md) | 小さな変更は一人で担当し、独立した作業だけを並行して進め、最後にまとめて確認する |
| [業務知識](./docs/practice_ja.md) | 用語やルールとその出典をプロジェクト Wiki にまとめ、定義の抜けや食い違いを見つける |
| [進捗の共有](./docs/protocol_ja.md#board) | セッションを替えても、担当者、確認条件、止まっている作業がわかる |
| [ローカル作業画面](./docs/team_ja.md#dashboard) | オフラインで担当者、作業を止めている要因、次の作業を確認できます。 |
| [ルールの比較と見直し](./docs/team_ja.md#trial) | 手戻りが減ったかを調べ、初回合格率の低下やコストの増加を確認できます。 |
| [ワークフローと手戻り](./docs/team_ja.md#flow) | 機能追加、修正、リファクタリング、レビューのひな形から始め、影響のある工程だけをやり直せます。 |
| [並行開発とレビュー](./docs/team_ja.md#worktrees) | 複数の作業ツリーで重なる変更を見つけ、修正を担当者に戻せます。 |
| [失敗の繰り返し](./docs/practice_ja.md) | 過去の失敗と照合し、確認済みの事実と仮説を分け、同じ条件での再試行を防ぐ |
| [任意の連携](./docs/practice_ja.md) | 既存の CodeGraph で呼び出し元を調べる。セッションの開始時と終了時に残作業を知らせる |
| [資料の選択](./docs/maintenance_ja.md) | 開発、レビュー、テスト、運用ごとに資料を選び、必読のルールも確認する |
| [矛盾の解消](./SKILL_ja.md) | 資料、コード、修正記録の更新時期を照合し、有効な制約を残す |
| [権限の確認](./docs/getting-started_ja.md) | リリースやデータベースの変更には改めて承認を確認する。過去のログは承認の代わりにはならない |
| [結果の報告](./SKILL_ja.md) | 変更点、検証結果、利用者が実際にできたことを分けて伝える |

<a id="testing"></a>

## 開発とテスト

| 作業 | できること |
| --- | --- |
| [ファイル比較](./docs/getting-started_ja.md#snapshot) | 導入前でも未コミットの変更を含め、指定ファイルを比較する |
| [テスト計画](./docs/feedback_ja.md) | 差分から確認が必要な機能、API、境界条件を洗い出す |
| [実行前の確認](./docs/checks_ja.md) | タイムアウトや実行環境が条件を満たすか調べる |
| [テスト記録](./docs/checks_ja.md) | 指定したコマンドの結果を残す。再試行が成功しても最初の失敗を残す |
| [引き継ぎの確認](./docs/feedback_ja.md) | 記録したファイルと依存関係を照合し、再テストの対象を確認する |
| [初回結果の集計](./docs/review_ja.md) | 再試行と区別し、各リポジトリの初回結果をタスクごとにまとめる |
| [比較実験](./examples/README_ja.md) | 同じタスクの実測記録を使い、所要時間、トークン数、手動修正の回数を比較する |
| [履歴の再現](./examples/history/README_ja.md) | 公開コミットで変更をたどり、再テストが必要な場合を調べる |
| [ローカルレポート](./docs/maintenance_ja.md) | 導入状況、検証結果、期間比較をオフラインで読める HTML にまとめる |

<a id="cli-reference"></a>

<details>
<summary>コマンド早見表 · 目的からコマンドを探す</summary>

キットのルートで `python scripts/aios.py --help` を実行します。個別のオプションは `python scripts/aios.py memory --help` のように確認できます。

| 目的 | サブコマンド |
| --- | --- |
| プロジェクト調査 | `detect` `profile` `workspace` |
| 導入と設定 | `init` `bridge` |
| 点検と更新 | `doctor` `validate` `upgrade` |
| 資料の検索 | `context` `focus` |
| 記憶の整理 | `memory` |
| 作業の引き継ぎ | `handoff` `resume` `relay` `board` |
| ローカル作業画面 | `dashboard` `events` |
| ルールの比較と見直し | `trial` |
| ワークフローと手戻り | `flow` |
| 並行開発とレビュー | `worktrees` |
| 知識と振り返り | `knowledge` `learn` |
| 任意のツール | `graph` `hook` |
| ツールの選定と導入 | `catalog` `recommend` `install` |
| ロックの互換性 | `portable-locks` |
| テスト計画と検証 | `snapshot` `plan` `preflight` `feedback` |
| 結果の記録 | `capture` `observe` |
| 初回結果と引き継ぎの検証 | `first-attempts` `recovery-check` |
| 効果測定 | `metrics` `insights` |
| サンプルの実行 | `demo` `benchmark` `case-study` |
| キットの自己診断 | `check` |

</details>

<details>
<summary>利用時に確認が必要な点</summary>

| 対象 | 制限 |
| --- | --- |
| 自動検出 | ルートから 2 階層下までが対象です。候補のコマンドは実際に試してください。 |
| 記憶とルール | 記録を統合するか、修正内容をルールにするかは利用者が決めます。 |
| Skill と MCP | 確認するのはローカルの情報です。最新版やサービスの稼働状況は別途確認してください。 |
| 引き継ぎと測定 | 比較対象は記録したファイルだけです。時間やトークンの削減量を知るには実測値が必要です。 |

</details>

[導入時のトラブル](./docs/adoption_ja.md) · [更新と復元](./docs/upgrade_ja.md) · [変更履歴](./CHANGELOG_ja.md) · [開発に参加する](./CONTRIBUTING_ja.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 以上 · 基本機能は標準ライブラリのみ · [Apache-2.0](./LICENSE) · v4.0.0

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

[desk]: https://gaogushenling.github.io/ai-project-os/ja/workbench/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
[profile]: ./docs/adoption_ja.md
[notes]: ./docs/maintenance_ja.md
[relay]: ./docs/protocol_ja.md
[catalog]: ./references/recommended-integrations_ja.md
[improve]: ./docs/workspace_ja.md
[outcomes]: ./docs/outcomes_ja.md
[tools]: ./docs/tools_ja.md
