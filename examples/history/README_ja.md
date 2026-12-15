# 引き継ぎの再確認が必要になるとき。実際の 4 コミットで検証

[中文](./README.md) | [English](./README_en.md) | **日本語** | [Русский](./README_ru.md) · [サンプルに戻る](../README_ja.md)

同じ JSON ファイルにある 2 つのリストのうち、片方だけが変わった場合、もう一方についての結論は引き継げるでしょうか。AI Project OS の履歴をすべて含むクローンのルートで、Python 3.11 以上と Git を使って次のコマンドを実行します。

```sh
python scripts/aios.py case-study
python scripts/aios.py case-study --format json
```

現行の CLI が一時ディレクトリで 3 件の引き継ぎを再現します。基準となる [`142461c`](https://github.com/gaogushenling/ai-project-os/commit/142461c97736e568fb1f7d0ad8dad2862a5564ca)（v0.2.0）から `references/recommended-integrations.json` の Superpowers の `impacts` と、`assets/project-os/docs/ai/memory.json` の `entry_contract` にある `required` と `optional` を記録します。各コミットでリストの値と順序を基準と照合し、元の結論が有効かどうかを別途判定します。

- [`ac65e31`](https://github.com/gaogushenling/ai-project-os/commit/ac65e31e0cdbb1f59800bd5488a5f2e96cdd285a) でドキュメントの既定言語が変わりました。3 つのリストは同じです。
- [`8f714ec`](https://github.com/gaogushenling/ai-project-os/commit/8f714ec807963826b198e870ebf53ed8861274b6) で Superpowers の影響範囲に `external-write` が加わりました。
- [`56494f0`](https://github.com/gaogushenling/ai-project-os/commit/56494f0aa944655ba1a50c7146c83a84d4aef3d6)（v0.3.0）でもこの変更は残り、任意項目に `file_sha256` が追加されました。必須項目は変わりませんでした。

| 9 回の判定 | 再利用 | うち誤用 | 有効な結論の再確認 |
| --- | ---: | ---: | ---: |
| `history_only` | 9 | 3 | 0 |
| `revision_only` | 0 | 0 | 6 |
| `checked` | 5 | 0 | 1 |

直近の合格記録だけを使うと誤用は 3 回です。同じカタログの変更を最後の 2 コミットで 1 回ずつ数えています。コミットごとにすべて再確認すると、有効な結論も 6 回確認します。`resume --require-current` は対象ファイルをバイト単位で照合し、古くなった結論を 3 回とも検出しました。必須項目と任意項目は同じファイルにあるため、今も有効な結論を 1 回再確認する必要がありました。

`--format json` で完全なコミット ID、基準のリスト `expected`、各時点の実測値 `observed` を確認できます。スクリプトはオフラインで Git オブジェクトを直接読みます。ブランチの切り替えや過去のコードの実行は行いません。引き継ぎ記録は今回の検証用に再作成しています。9 回の判定には同一プロジェクトの 2 ファイルを用い、相互に関連があります。クライアントの性能や所要時間、トークン消費は測定していません。

履歴が足りない場合は完全なクローンを使ってください。浅いクローンの場合は `origin` がこのプロジェクトを指すことを確認してから、オンラインで `git fetch --unshallow origin` を実行できます。ソースアーカイブでは `python scripts/aios.py benchmark` を試せます。

[実測データをダウンロード](./results.json) · [再現可能な結果を共有する](../../CONTRIBUTING_ja.md)
