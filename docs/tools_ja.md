# 複数のツールでプロジェクトの指示を共有する

[中文](./tools.md) | [English](./tools_en.md) | **日本語** | [Русский](./tools_ru.md)

ツールを替えるときは[引き継ぎ仕様](./protocol_ja.md)に従い、受け手の作業コピーで最新の報告と該当するすべてのルートを確認します。ログのコマンドやパケットは操作を許可するものではありません。

プロジェクトの情報は 1 か所にまとめて管理します。エディターで共同作業のルートディレクトリを開き、参照を追加する前に、すでに適用されている指示を確認してください。クライアントが正しいルートの指示を読み込んでいる場合は、ブリッジの設定を省略できます。

| クライアントと参考資料 | ツール指定 | 共同作業のルートに置くファイル |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/guides/agents-md/) | `codex` | プロジェクトメモリへの参照を含む `AGENTS.md` |
| [Claude Code](https://code.claude.com/docs/en/memory) | `claude` | `CLAUDE.md` |
| [Cursor のプロジェクトルール](https://cursor.com/docs/context/rules) | `cursor` | `.cursor/rules/ai-project-os.mdc` |
| [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions) | `copilot` | `.github/copilot-instructions.md` |

## [子リポジトリから Codex と Copilot に何が見えるか](../examples/cases/README_ja.md#client-discovery)

独立した子リポジトリで起動する場合は、親のルールが読み込まれるかを確認してください。次のコマンドは対象を変えずに上位の設定ファイルの有無も調べます。

```sh
python scripts/aios.py detect --target ../product/child --check-parents
python scripts/aios.py doctor --target ../product/child --check-parents
```

[診断と適用範囲](./adoption_ja.md)

## 既存プロジェクトを接続する

先に共同作業レイヤーを初期化します。既存の `AGENTS.md` に project-memory スキルへのリンクがない場合は、キットのルートで追記する行をプレビューしてください。ここではプロジェクトのパスの例として `../notes` を使います。

```sh
python scripts/aios.py bridge --target ../notes --tool codex
python scripts/aios.py bridge --target ../notes --tool codex --apply
```

クライアントに別の入口が必要な場合は、該当するツールを指定します。最初にプレビューしてください。

```sh
python scripts/aios.py bridge --target ../notes --tool claude
python scripts/aios.py bridge --target ../notes --tool claude --apply
```

追加ブロックより前の既存の Markdown はバイト単位で保持されます。同じコマンドを繰り返してもブロックは変化しません。管理対象ブロックが変更されている場合や、指定したファイル名で独自の Cursor ルールがすでに存在する場合は、手作業での確認が必要です。異なる表現で書かれた既存の参照があれば、手作業で調整する必要が生じることもあります。コミット前に差分を確認してください。設定を解除するときは、`ai-project-os:begin` と `ai-project-os:end` で囲まれたブロックだけを削除します。新規作成されたファイルが未変更であれば、そのファイルを削除することもできます。

## 実際のクライアントで確認する

下記の照合コマンドは単体キットのルートで実行し、`../notes` を対象のルートに置き換えます。プロジェクト内のスキルを使う場合は、初期化済みのプロジェクトのルートで `python -B .agents/skills/ai-project-os/scripts/aios.py context --target . --route verify` を実行します。

プロジェクトのルートで新しいセッションを開きます。ファイルを編集したりコマンドを実行したりせずに、テスト作業に適用される指示ファイル、テストの作業ディレクトリ、最初の検証ゲートを列挙するようクライアントに依頼してください。回答を `docs/ai/project.json` の内容および `python scripts/aios.py context --target ../notes --route verify` の出力と比較します。子リポジトリも使う場合は、そのディレクトリから同じ確認を行います。クライアントのバージョン、ワークスペースのルート、実際に参照された情報源、優先して適用された設定を記録してください。

自動テストでは、生成ファイル、ローカルルールの保持、繰り返し実行しても結果が変わらないことを確認します。クライアントが指示を読み込む動作は設定、バージョン、ワークスペースによって異なるため、別途確認してください。参照を追加しても、権限の付与、連携機能の有効化、メモリの複製は行われません。
