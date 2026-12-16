# AI Project OS への貢献

[中文](./CONTRIBUTING.md) | [English](./CONTRIBUTING_en.md) | **日本語** | [Русский](./CONTRIBUTING_ru.md)

[引き継ぎ結果を共有](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ja.md) · [検証事例](./examples/cases/README_ja.md)

[AI に引き継ぎを読んでもらう](https://gaogushenling.github.io/ai-project-os/ja/read-handoff/) · インストール不要

Claude Code または Cursor で試しましたか？ A と B で勧められた手順を [#1](https://github.com/gaogushenling/ai-project-os/issues/1) にお寄せください。コメントは公開されます。会話の原文は載せないでください。

導入時の問題を再現できる形で報告することも、大切な貢献です。[オフラインの例](./examples/README_ja.md)を試し、同じタスクをエディターから実行してみてください。指示、作業ディレクトリ、コマンドのうち、最初に想定と違った点を記録します。

- [導入やアップグレードの問題を報告する](https://github.com/gaogushenling/ai-project-os/issues/new?template=bug_report.md)際は、架空の最小ディレクトリ構成と、失敗したコマンドを正確に記載してください。
- [作業手順を提案する](https://github.com/gaogushenling/ai-project-os/issues/new?template=workflow.md)際は、利用者が得たい結果と、それを確認する方法を説明してください。
- 互換性に関する報告には[クライアントの確認手順](./docs/tools_ja.md)を使い、バージョン、起動ディレクトリ、優先される設定、実際に読み込まれたファイルを記載してください。

認証情報、実際の引き継ぎ記録、内部ホスト名、端末固有のパスを取り除いてください。機密情報は公開 Issue に記載しないでください。中国語、英語、日本語、ロシア語での参加を歓迎します。

## 再現可能な結果を共有する

次のどちらか一方を実行します。完全なクローンで[このリポジトリの履歴](./examples/history/README_ja.md)を再現するには 1 つ目を使います。実際の比較データがある場合は[ペアの形式](./examples/README_ja.md)でローカルに `pairs.json` を用意して 2 つ目を使います。

```sh
python scripts/aios.py case-study --format json
python scripts/aios.py benchmark --pairs pairs.json --format json
```

タスク、コミット、参照できる資料、モデルとツールの設定をそろえます。毎回新しいセッションを使い、どちらを先に実行するかを交互に変えてください。計測の開始と終了、正解、完了、同じミスの繰り返しの判断基準を先に決めます。失敗例、差がない例、遅くなった例も残し、未測定のトークン数は省略するか `null` にします。

[結果の報告](https://github.com/gaogushenling/ai-project-os/issues/new?template=evidence.md)にはバージョン、公開可能な再現手順、匿名の集計結果と限界を記載します。会話の原文や非公開のファイルを添付しないでください。

## プルリクエストを送る前に

Python 3.11 以上と Git を用意し、キットのルートで実行します。

```sh
python -m unittest discover -s tests -v
python scripts/aios.py check --demo
git diff --check
```

実行時の依存は標準ライブラリに限定します。回帰テストを追加し、利用者から見た変更点を簡潔に説明して、4 言語の文書を更新してください。一時プロジェクトで、プレビューがファイルを書き換えないことと、変更を元に戻せることを確かめます。プロトコル変更時は前のリリースのテンプレートを比較元として保存し、独自の変更がある場合の更新とロールバックを試してください。

## 文書の言語

中国語版のファイル名には言語の接尾辞を付けません。英語版、日本語版、ロシア語版にはそれぞれ `_en.md`、`_ja.md`、`_ru.md` を使います。各ページの言語切り替えと実行可能なコマンドを維持し、本文のリンクは同じ言語のガイドに向けます。旧形式の `_zh.md` は中国語版への案内として残しています。

## 優先順位を決めるために

既存ルールとの両立、子リポジトリから親の設定を発見できない例、何度も人が訂正した事例が特に役立ちます。確認できた結果と限界を記載してください。デモが検証するのはローカルの動作だけです。
