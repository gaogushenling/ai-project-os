# ソースコードが公開されているおすすめのスキル集と MCP サーバー

[中文](./recommended-integrations.md) | [English](./recommended-integrations_en.md) | **日本語** | [Русский](./recommended-integrations_ru.md)

このカタログは候補を紹介するためのものです。選択はユーザーに委ね、自動でインストールしたり有効にしたりしません。ユーザーが明示的に選択した場合、既定ではプロジェクト単位でインストールします。機械可読な情報は `recommended-integrations.json` にあります。

第三者のスキルはプロジェクトで指定した `skill_directory` に置きます。共同作業レイヤー自体の入口は `.agents/skills/project-memory` に固定します。MCP 設定は `mcp_config` に指定したパスに保存します。テンプレートの既定値はそれぞれ `.agents/skills` と `.codex/config.toml` です。別のツールを使う場合は `docs/ai/capabilities.json` でそのツールに合わせて参照先を変更します。選択内容は `docs/ai/capabilities.json` に、リビジョンは `docs/ai/capabilities.lock.json` に記録します。グローバルにインストールするには、ユーザーの明示的な選択が必要です。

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
| OpenSpec | Scenario | 仕様駆動開発における提案、実装、検証 | OpenSpec の導入を明示的に選んだ場合、または既に OpenSpec ワークスペースがある場合 | [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Open Source | [MIT](https://github.com/Fission-AI/OpenSpec/blob/main/LICENSE) |
| Vercel Agent Skills | Scenario / Production-risk | React Best Practices, Web Design Guidelines, Deploy to Vercel | React や Next.js での開発、Web サイトのレビュー、Vercel へのデプロイ | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Open Source | [MIT](https://github.com/vercel-labs/agent-skills#license) |
| Cloudflare Skills | Scenario / Production-risk | Web Performance, Wrangler | Web パフォーマンスの診断や Cloudflare Workers の利用 | [cloudflare/skills](https://github.com/cloudflare/skills) | Open Source | [Apache-2.0](https://github.com/cloudflare/skills/blob/main/LICENSE) |
| Awesome GitHub Copilot | Scenario / Production-risk | コードベースの把握、リファクタリング計画、仕様の抽出、ハーネスエンジニアリング、高リスク操作の検証 | 内容を確認した開発品質向上用のスキルを 1 つ明示的に選択した場合 | [github/awesome-copilot](https://github.com/github/awesome-copilot) | Open Source | [MIT](https://github.com/github/awesome-copilot/blob/main/LICENSE) |
| Agent Skill Eval | Scenario | スキルのセキュリティ監査、機能評価、起動条件のテスト、バージョン間の回帰テスト、トークンコストの評価 | 第三者のスキルの導入、更新、比較、開発 | [aws-samples/sample-agent-skill-eval](https://github.com/aws-samples/sample-agent-skill-eval) | Open Source | [MIT-0](https://github.com/aws-samples/sample-agent-skill-eval/blob/main/LICENSE) |
| Sentry Agent Skills | Scenario / Production-risk | SDK 導入支援、Sentry の問題の修正、PR で指摘された問題への対応 | 既に Sentry を利用しているプロジェクト | [getsentry/sentry-agent-skills](https://github.com/getsentry/sentry-agent-skills) | Open Source | [Apache-2.0](https://github.com/getsentry/sentry-agent-skills#license) |
| Microsoft Skills | Scenario | Microsoft SDK, Azure, Foundry, MCP Builder | Microsoft の技術スタックを使う場合や MCP サーバーを開発する場合 | [microsoft/skills](https://github.com/microsoft/skills) | Open Source | [MIT](https://github.com/microsoft/skills/blob/main/LICENSE) |
| Agent Toolkit for AWS | Scenario | AWS のアーキテクチャ、SDK、IaC、可観測性、セキュリティ、DevSecOps | AWS 上で構築または運用しているプロジェクト | [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | Open Source | [Apache-2.0](https://github.com/aws/agent-toolkit-for-aws/blob/main/LICENSE) |

「主な機能」は推奨理由を説明するための抜粋です。リポジトリの全内容を網羅していません。大規模なコミュニティのスキル集は、対象のスキルを選んで内容を確認してから使います。無条件で全体を有効にしてはいけません。

## MCP サーバー

| プロジェクト | 区分 | 推奨する場面 | リポジトリ | ライセンス区分 | ライセンス |
| --- | --- | --- | --- | --- | --- |
| Playwright MCP | Scenario | 実ブラウザーでの操作、スクリーンショット、エンドツーエンドの受け入れ確認が必要な Web プロジェクト | [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-mcp/blob/main/LICENSE) |
| GitHub MCP Server | Scenario | GitHub の Issue、PR、レビュー、Actions を使った共同作業 | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Open Source | [MIT](https://github.com/github/github-mcp-server/blob/main/LICENSE) |
| CodeGraph | Scenario | 複数ファイルにまたがる呼び出しの追跡、影響分析、アーキテクチャの把握、繰り返し行うコード検索 | [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) | Open Source | [MIT](https://github.com/colbymchenry/codegraph/blob/main/LICENSE) |
| Semgrep MCP Server | Scenario | コードの不具合、セキュリティ上の問題、機密情報、プロジェクトルールの違反を一定の規則で検査する場合 | [semgrep/semgrep](https://github.com/semgrep/semgrep) | Open Source | [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) |
| Context7 | Scenario | 第三者ライブラリの現行バージョンのドキュメントやコード例が必要な場合 | [upstash/context7](https://github.com/upstash/context7) | Open Source | [MIT](https://github.com/upstash/context7/blob/master/LICENSE) |
| Grafana MCP | Production-risk | メトリクス、ログ、トレース、アラート、イベントから本番環境の状況を裏付ける情報を集める場合 | [grafana/mcp-grafana](https://github.com/grafana/mcp-grafana) | Open Source | [Apache-2.0](https://github.com/grafana/mcp-grafana/blob/main/LICENSE) |
| SonarQube MCP Server | Scenario | SonarQube でのコード品質、セキュリティ上の問題、Quality Gate の確認 | [SonarSource/sonarqube-mcp-server](https://github.com/SonarSource/sonarqube-mcp-server) | Source-Available | [Sonar-Source-Available-1.0](https://github.com/SonarSource/sonarqube-mcp-server/blob/master/LICENSE) |
| Sentry MCP Server | Production-risk | Sentry の問題、トレース、リリース、プロジェクトデータの照会 | [getsentry/sentry-mcp](https://github.com/getsentry/sentry-mcp) | Source-Available | [FSL-1.1-Apache-2.0](https://github.com/getsentry/sentry-mcp/blob/main/LICENSE.md) |
| DBHub | Production-risk | PostgreSQL、MySQL、MariaDB、SQL Server、SQLite に対し、制限を設けたクエリを実行する場合 | [bytebase/dbhub](https://github.com/bytebase/dbhub) | Open Source | [MIT](https://github.com/bytebase/dbhub/blob/main/LICENSE) |

### Source-Available ライセンスに関する注意

- SonarQube MCP の現行ライセンスは競合しない用途での利用を認めています。OSI 承認のオープンソースライセンスには該当しません。
- Sentry MCP は現在 FSL-1.1 を採用しています。各バージョンのライセンスは、そのバージョンのリリースから 2 年後に Apache-2.0 に移行します。

### 高リスク操作の要件

- Grafana、SonarQube、Sentry では、原則として読み取り専用かつ最小権限の認証情報から始めます。外部への書き込みには別途確認が必要です。
- DBHub では、データベース側で読み取り専用に設定したアカウントを必ず使います。MCP 自体の SQL 読み取り専用チェックにアクセス制御を委ねてはいけません。行数制限とクエリのタイムアウトを設定し、利用前に [SQL Server の読み取り専用制限を回避できる問題](https://github.com/bytebase/dbhub/issues/349)の状況を再確認します。
- Context7 は外部のドキュメントサービスに接続します。クエリには機密情報、非公開のソースコード、機密性の高い業務データを含めません。

## 利用ルール

1. ユーザーの現在の目的を確認し、次にプロジェクト内の根拠を調べます。ユーザーの明示的な選択を優先します。
2. 目的を達成できる最小限の機能だけを推奨し、インストールします。多くの機能があるという理由で一括インストールや一括有効化をしません。
3. インストール前にリポジトリ、現行ライセンス、保守状況、対象スキルまたは MCP サーバーの具体的な内容を再確認します。
4. Source-Available の場合は、予定している用途がライセンスの制限に適合することを確認し、インストール時に正確なライセンス名を指定して明示的に同意します。
5. 原則としてプロジェクト単位でインストールします。グローバルに導入するのは、全プロジェクトで共通に使う必要がある個人向け機能に限ります。
6. 認証情報の取り扱い、外部への書き込み、本番環境の読み取り、データベース操作については、インストール済みでも実行前に明示的な確認を取ります。
