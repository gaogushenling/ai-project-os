# ソースコードが公開されているおすすめのスキル集と MCP サーバー

[中文](./recommended-integrations.md) | [English](./recommended-integrations_en.md) | **日本語** | [Русский](./recommended-integrations_ru.md)

このカタログは候補を紹介するためのものです。選択はユーザーに委ね、自動でインストールしたり有効にしたりしません。ユーザーが明示的に選択した場合、既定ではプロジェクト単位でインストールします。機械可読な情報は `recommended-integrations.json` にあります。

第三者のスキルはプロジェクトで指定した `skill_directory` に置きます。共同作業レイヤー自体の入口は `.agents/skills/project-memory` に固定します。MCP 設定は `mcp_config` に指定したパスに保存します。テンプレートの既定値はそれぞれ `.agents/skills` と `.codex/config.toml` です。別のツールを使う場合は `docs/ai/capabilities.json` でそのツールに合わせて参照先を変更します。選択内容は `docs/ai/capabilities.json` に、リビジョンは `docs/ai/capabilities.lock.json` に記録します。グローバルにインストールするには、ユーザーの明示的な選択が必要です。

**上流の確認日 2026-12-15**　既存のツールを確認し、ブラウザー操作の機能が足りなければ[用途に応じて選びます](https://github.com/microsoft/playwright-cli#playwright-cli-vs-playwright-mcp)。

- 日常の操作や画面の記録には Playwright CLI、セッションを維持する調査には Playwright MCP、性能や通信の分析には Chrome DevTools MCP を選びます。
- `--tag browser` で推奨理由と ID を確認できます。タグと区分を併用した場合は両方に一致するスキルに絞り込みます。

```sh
python scripts/list_recommended_integrations.py --tag browser
```

## プロジェクトに合わせて選ぶ

キットのルートで `PROJECT` をプロジェクトのパスに置き換えます。依存関係、既存の機能、ロック情報をオフラインで調べ、タスクに合わせて既定で最大 3 件提案します。候補がない場合もあります。`--limit` は 1～10 です。`alternatives` で既存のテストが使えるか確認します。

```sh
python scripts/aios.py recommend --target PROJECT --task "browser test" --limit 3 --format json
```

`issues` には参照先の移行、ロックとの差異、機能の重複などが表示されます。上流の最新版やサービスの稼働状況は別途確認してください。既定では本番リスクのある候補を除外します。デプロイの提案には `--include-production-risk` と `deploy to Vercel` などの明示的な依頼が必要です。インストール、有効化、デプロイは実行しません。

## 掲載基準

- **スキルプロジェクト**は、作業手順、プロンプト、推奨される実践方法を通じて、特定の種類のタスクをどう進めるかをエージェントに示します。
- **MCP サーバー**は、ブラウザー、コード管理サービス、可観測性基盤、データベースなどにアクセスするためのツールをエージェントに提供します。
- **掲載はソースリポジトリごとに 1 件**とします。主な機能を同じ項目にまとめ、リポジトリ、メンテナー、ライセンスの情報が重複しないようにします。

ソースコードが公開されていて、ライセンスが明確で、メンテナーを特定でき、実装を調べられるプロジェクトを掲載します。ライセンスの区分は次のとおりです。

- **Open Source** は OSI が承認したオープンソースライセンスを採用しています。
- **Source-Available** はソースコードを閲覧できますが、用途、競合製品での利用、再配布などに制限がある場合があります。オープンソースとは区別してください。

インストール前には、現行バージョンのソースコード、ライセンス、利用条件を必ず再確認します。大規模なスキル集からは、選択した個別スキルだけをインストールします。リポジトリを丸ごと導入しないでください。

## 推奨区分

- **Baseline** は幅広い場面で役立ち、既定で候補として表示できます。インストールするかどうかはユーザーが決めます。
- **Scenario** はユーザーの目的に合う場合、またはプロジェクト内に必要性を示す根拠がある場合だけ表示します。
- **Production-risk** は認証情報、外部への書き込み、本番環境に関わります。ユーザーが該当する目的を明示した場合だけ表示し、実行前に再度確認を取ります。

同じリポジトリに異なる区分の機能が含まれる場合があります。実際に使う機能ごとに判断します。インストールしても、外部への書き込みや本番操作の権限は付与されません。

## スキルプロジェクト

| プロジェクト | 区分 | 主な機能 | 推奨する場面 | リポジトリ | ライセンス区分 | ライセンス |
| --- | --- | --- | --- | --- | --- | --- |
| Superpowers | Baseline / Scenario | 完了報告前の検証、デバッグ、TDD、計画、コードレビュー、Git ワークツリー、ブランチ作業の完了処理 | 開発工程全体をカバーする作業手順を整えたいとき | [obra/superpowers](https://github.com/obra/superpowers) | Open Source | [MIT](https://github.com/obra/superpowers/blob/main/LICENSE) |
| Terminal Skills | Scenario | Docker Helper, SQL Optimizer | コンテナの設定やトラブル対応、または実測で確認した SQL の性能問題の調査 | [TerminalSkills/skills](https://github.com/TerminalSkills/skills) | Open Source | [Apache-2.0](https://github.com/TerminalSkills/skills/blob/main/LICENSE) |
| UI/UX Pro Max | Scenario | UI/UX Pro Max | 新しい画面の作成、ビジュアルの方向性の検討、デザインシステムの構築、複数の技術スタックにわたる UI 設計 | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Open Source | [MIT](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/LICENSE) |
| OpenSpec | Scenario | 探索、提案、実装、検証、アーカイブ。OpenSpec CLI と検証用の設定を確認 | OpenSpec の導入を明示的に選んだ場合、または既に OpenSpec ワークスペースがある場合 | [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Open Source | [MIT](https://github.com/Fission-AI/OpenSpec/blob/main/LICENSE) |
| Vercel Agent Skills | Scenario / Production-risk | React Best Practices, Web Design Guidelines, Deploy to Vercel | React や Next.js での開発、Web サイトのレビュー、Vercel へのデプロイ | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Open Source | [MIT](https://github.com/vercel-labs/agent-skills#license) |
| Cloudflare Skills | Scenario / Production-risk | Web Performance, `cf-cli`, Wrangler | Web 性能の分析。新規は cf、既存の Wrangler 設定や明示的な指定がある場合は Wrangler | [cloudflare/skills](https://github.com/cloudflare/skills) | Open Source | [Apache-2.0](https://github.com/cloudflare/skills/blob/main/LICENSE) |
| Awesome GitHub Copilot | Scenario / Production-risk | コードベースの把握、リファクタリング計画、仕様の抽出、ハーネスエンジニアリング、高リスク操作の検証 | 内容を確認した開発品質向上用のスキルを 1 つ明示的に選択した場合 | [github/awesome-copilot](https://github.com/github/awesome-copilot) | Open Source | [MIT](https://github.com/github/awesome-copilot/blob/main/LICENSE) |
| Agent Skill Eval | Scenario | スキルのセキュリティ監査、機能評価、起動条件のテスト、バージョン間の回帰テスト、トークンコストの評価 | スキルの比較。別途 skill-eval、一部の評価には Claude CLI も必要 | [aws-samples/sample-agent-skill-eval](https://github.com/aws-samples/sample-agent-skill-eval) | Open Source | [MIT-0](https://github.com/aws-samples/sample-agent-skill-eval/blob/main/LICENSE) |
| Sentry Agent Plugin | Production-risk | `sentry-get-started`, `sentry-instrument`, `sentry-debug-issue` | 承認済みの SDK 導入、計測、障害調査 | [getsentry/agent-plugin](https://github.com/getsentry/agent-plugin) | Open Source | [MIT](https://github.com/getsentry/agent-plugin/blob/main/LICENSE) / [Apache-2.0](https://github.com/getsentry/agent-plugin/blob/main/skills/sentry-get-started/SKILL.md) |
| Microsoft Skills | Scenario | `mcp-builder`, `azure-cosmos-db-py` | MCP サーバー開発または Python での Azure Cosmos DB 利用 | [microsoft/skills](https://github.com/microsoft/skills) | Open Source | [MIT](https://github.com/microsoft/skills/blob/main/LICENSE) |
| Agent Toolkit for AWS | Scenario | `aws-sdk-python-usage`, `aws-sdk-js-v3-usage` | 使用中の AWS SDK の言語に合わせて選択 | [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | Open Source | [Apache-2.0](https://github.com/aws/agent-toolkit-for-aws/blob/main/LICENSE) |
| Playwright CLI | Scenario | `playwright-cli` | ブラウザーの操作、画面の記録、テスト生成。CLI とブラウザーは別途必要 | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-cli/blob/main/LICENSE) |
| Anthropic Skill Creator | Scenario | `skill-creator` | 作成と評価。組み込みの同名スキルとの重複に注意。起動条件の自動評価には Claude CLI が必要 | [anthropics/skills](https://github.com/anthropics/skills) | Open Source | [Apache-2.0](https://github.com/anthropics/skills/blob/main/skills/skill-creator/LICENSE.txt) |

「主な機能」は推奨理由を説明するための抜粋です。リポジトリの全内容を網羅していません。大規模なコミュニティのスキル集は、対象のスキルを選んで内容を確認してから使います。無条件で全体を有効にしてはいけません。

## MCP サーバー

| プロジェクト | 区分 | 推奨する場面 | リポジトリ | ライセンス区分 | ライセンス |
| --- | --- | --- | --- | --- | --- |
| Playwright MCP | Scenario | セッションを維持したページ調査、または CLI が使えない環境 | [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-mcp/blob/main/LICENSE) |
| Chrome DevTools MCP | Scenario | Chrome のパフォーマンストレース、通信、コンソールエラーの調査 | [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Open Source | [BSD-3-Clause](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/LICENSE) |
| GitHub MCP Server | Scenario | GitHub の Issue、PR、レビュー、Actions を使った共同作業 | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Open Source | [MIT](https://github.com/github/github-mcp-server/blob/main/LICENSE) |
| CodeGraph | Scenario | 複数ファイルにまたがる呼び出しの追跡、影響分析、アーキテクチャの把握、繰り返し行うコード検索 | [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) | Open Source | [MIT](https://github.com/colbymchenry/codegraph/blob/main/LICENSE) |
| Semgrep MCP Server | Scenario | コードの不具合、セキュリティ上の問題、機密情報、プロジェクトルールの違反を一定の規則で検査する場合 | [semgrep/semgrep](https://github.com/semgrep/semgrep) | Open Source | [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) |
| Context7 | Scenario | 第三者ライブラリの現行バージョンのドキュメントやコード例が必要な場合 | [upstash/context7](https://github.com/upstash/context7) | Open Source | [MIT](https://github.com/upstash/context7/blob/master/LICENSE) |
| Grafana MCP | Production-risk | メトリクス、ログ、トレース、アラート、イベントから本番環境の状況を裏付ける情報を集める場合 | [grafana/mcp-grafana](https://github.com/grafana/mcp-grafana) | Open Source | [Apache-2.0](https://github.com/grafana/mcp-grafana/blob/main/LICENSE) |
| SonarQube MCP Server | Scenario | SonarQube でのコード品質、セキュリティ上の問題、Quality Gate の確認 | [SonarSource/sonarqube-mcp-server](https://github.com/SonarSource/sonarqube-mcp-server) | Source-Available | [Sonar-Source-Available-1.0](https://github.com/SonarSource/sonarqube-mcp-server/blob/master/LICENSE) |
| Sentry MCP Server | Production-risk | Sentry の問題、トレース、リリース、プロジェクトデータの照会 | [getsentry/toolkit](https://github.com/getsentry/toolkit) | Source-Available | [FSL-1.1-Apache-2.0](https://github.com/getsentry/toolkit/blob/main/LICENSE.md) |
| DBHub | Production-risk | PostgreSQL、MySQL、MariaDB、SQL Server、Oracle、ClickHouse、SQLite への管理された読み取り専用クエリ | [bytebase/dbhub](https://github.com/bytebase/dbhub) | Open Source | [MIT](https://github.com/bytebase/dbhub/blob/main/LICENSE) |

### 既存プロジェクトの更新

- [旧 Sentry Skills](https://github.com/getsentry/sentry-agent-skills) はメンテナンスが終了しました。新規導入時は `sentry-agent-plugin` から個別に選択します。[配布リポジトリ](https://github.com/getsentry/sentry-for-ai#distribution) は MIT、掲載した 3 つのスキルはそれぞれ Apache-2.0 です。`sentry-mcp` の ID は維持し、参照先を Toolkit に変更しました。ローカルの stdio には `sentry mcp` を推奨します。カタログを更新してもロックファイルやサービスの有効状態は変わりません。
- 集合を指していた `microsoft-sdk-skills` と `aws-skills` は表の個別 ID に切り替えてください。Anthropic のライセンスは選択したスキルだけに適用されます。CLI は別途導入します。
- GitHub MCP は[読み取り専用](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md)で必要最小限のツールから始めます。ブラウザーのプロファイルを分け、Chrome DevTools MCP の統計送信は `--no-usage-statistics`、CrUX への URL 送信は `--no-performance-crux` で無効にできます。[CodeGraph](https://github.com/colbymchenry/codegraph/blob/main/TELEMETRY.md) は `DO_NOT_TRACK=1` でテレメトリと更新確認を停止できます。

### Source-Available ライセンスに関する注意

- SonarQube MCP の現行ライセンスは競合しない用途での利用を認めています。OSI 承認のオープンソースライセンスには該当しません。
- Sentry MCP は現在 FSL-1.1 を採用しています。各バージョンのライセンスは、そのバージョンのリリースから 2 年後に Apache-2.0 に移行します。

### 高リスク操作の要件

- Grafana、SonarQube、Sentry では、原則として読み取り専用かつ最小権限の認証情報から始めます。外部への書き込みには別途確認が必要です。
- DBHub では DB 側で読み取り専用のアカウントを用意し、行数と実行時間を制限します。[過去の問題 #349](https://github.com/bytebase/dbhub/issues/349) はクローズ済みです。実環境のバージョンと権限を確認してください。
- Context7 は外部のドキュメントサービスに接続します。クエリには機密情報、非公開のソースコード、機密性の高い業務データを含めません。

## 利用ルール

1. ユーザーの現在の目的を確認し、次にプロジェクト内の根拠を調べます。ユーザーの明示的な選択を優先します。
2. 目的を達成できる最小限の機能だけを推奨し、インストールします。多くの機能があるという理由で一括インストールや一括有効化をしません。
3. インストール前にリポジトリ、現行ライセンス、保守状況、対象スキルまたは MCP サーバーの具体的な内容を再確認します。
4. Source-Available の場合は、予定している用途がライセンスの制限に適合することを確認し、インストール時に正確なライセンス名を指定して明示的に同意します。
5. 原則としてプロジェクト単位でインストールします。グローバルに導入するのは、全プロジェクトで共通に使う必要がある個人向け機能に限ります。
6. 認証情報の取り扱い、外部への書き込み、本番環境の読み取り、データベース操作については、インストール済みでも実行前に明示的な確認を取ります。

## カタログの保守

必要に応じてオンラインで実行します。Git で各デフォルトブランチのパスと README のライセンス見出しを調べ、コミット SHA を表示します。上流コードのチェックアウトや実行は行いません。保守状況、ライセンス条項、動作は別途確認してください。

```sh
python -B scripts/check_catalog_sources.py
```
