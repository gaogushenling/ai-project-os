# Рекомендуемые проекты навыков и серверы MCP с опубликованным исходным кодом

[中文](./recommended-integrations.md) | [English](./recommended-integrations_en.md) | [日本語](./recommended-integrations_ja.md) | **Русский**

Каталог помогает выбрать подходящие инструменты. Решение принимает пользователь. Рекомендованные компоненты не устанавливаются и не включаются автоматически. После явного выбора пользователя установка по умолчанию выполняется на уровне проекта. Машиночитаемые сведения хранятся в `recommended-integrations.json`.

Сторонние навыки размещайте в каталоге, заданном в `skill_directory`. Точка входа слоя совместной работы всегда находится в `.agents/skills/project-memory`. Настройки MCP записывайте по пути из `mcp_config`. Значения по умолчанию в шаблоне — `.agents/skills` и `.codex/config.toml` соответственно. Для других инструментов укажите соответствующие пути в `docs/ai/capabilities.json`. Выбранные компоненты записываются в `docs/ai/capabilities.json`, а их ревизии — в `docs/ai/capabilities.lock.json`. Глобальная установка требует явного выбора пользователя.

**Источники проверены 2026-12-15.** Сначала проверьте доступные инструменты. Если их недостаточно, [выберите инструмент под задачу](https://github.com/microsoft/playwright-cli#playwright-cli-vs-playwright-mcp).

- Для типовых действий и снимков экрана подойдёт Playwright CLI, для длительного исследования страниц — Playwright MCP, для диагностики производительности и сети — Chrome DevTools MCP.
- С параметром `--tag browser` выводятся рекомендации и идентификаторы. При сочетании фильтров тег и категория должны совпасть у одного навыка.

```sh
python scripts/list_recommended_integrations.py --tag browser
```

## Как подобрать инструменты для проекта

Запускайте из каталога комплекта, заменив `PROJECT` путём к проекту. Команда локально сверяет зависимости, имеющиеся возможности и файлы фиксации версий с задачей. По умолчанию выводится до трёх вариантов, иногда ни одного. Для `--limit` доступны значения от 1 до 10. Список `alternatives` помогает понять, достаточно ли имеющихся тестов.

```sh
python scripts/aios.py recommend --target PROJECT --task "browser test" --limit 3 --format json
```

В разделе `issues` отмечены перенос исходников, расхождения с зафиксированным состоянием и дублирование возможностей. Последние версии и доступность сервисов проверяйте отдельно. Варианты с риском для рабочей среды по умолчанию скрыты. Для рекомендации по развёртыванию нужны флаг `--include-production-risk` и прямой запрос, например `deploy to Vercel`. Команда ничего не устанавливает, не включает и не развёртывает.

## Критерии включения в каталог

- **Проекты навыков** описывают рабочие процессы, подсказки и проверенные практики. Они помогают агенту понять, как решать задачи определённого типа.
- **Серверы MCP** предоставляют инструменты, с помощью которых агент может обращаться к браузерам, платформам разработки, системам наблюдаемости и базам данных.
- **Одна рекомендация на репозиторий исходного кода.** Основные возможности репозитория объединены в одной записи, чтобы не дублировать сведения о репозитории, сопровождающих и лицензии.

В каталог входят проекты с опубликованным исходным кодом, ясно указанной лицензией, известными сопровождающими и доступной для проверки реализацией. Используются две категории лицензий.

- **Open Source** — лицензия на открытое ПО, одобренная OSI.
- **Source-Available** — исходный код можно просматривать, но лицензия может ограничивать цели использования, конкурирующее применение или распространение. Эту категорию следует отличать от Open Source.

Перед установкой обязательно перепроверьте исходный код, лицензию и условия использования текущей версии. Из крупных коллекций устанавливайте только выбранный навык. Не устанавливайте репозиторий целиком.

## Категории рекомендаций

- **Baseline** — широко применимые возможности, которые можно показывать по умолчанию. Решение об установке остаётся за пользователем.
- **Scenario** — показывайте только при соответствии цели пользователя или при наличии подтверждённой потребности проекта.
- **Production-risk** — работа с учётными данными, запись во внешние системы или операции в рабочей среде. Показывайте только при явном запросе соответствующей цели. Перед выполнением ещё раз запросите подтверждение.

В одном репозитории могут быть возможности разных категорий. Оценивайте конкретную возможность, которую планируете использовать. Установка не даёт разрешения на запись во внешние системы или операции в рабочей среде.

## Проекты навыков

| Проект | Категория | Основные возможности | Когда рекомендовать | Репозиторий | Тип лицензии | Лицензия |
| --- | --- | --- | --- | --- | --- | --- |
| Superpowers | Baseline / Scenario | Проверка перед завершением работы, отладка, TDD, планирование, ревью кода, рабочие деревья Git, завершение работы над веткой | Нужен инженерный процесс, охватывающий весь цикл разработки | [obra/superpowers](https://github.com/obra/superpowers) | Open Source | [MIT](https://github.com/obra/superpowers/blob/main/LICENSE) |
| Terminal Skills | Scenario | Docker Helper, SQL Optimizer | Настройка контейнеров и устранение неполадок либо подтверждённые проблемы с производительностью SQL | [TerminalSkills/skills](https://github.com/TerminalSkills/skills) | Open Source | [Apache-2.0](https://github.com/TerminalSkills/skills/blob/main/LICENSE) |
| UI/UX Pro Max | Scenario | UI/UX Pro Max | Новые интерфейсы, выбор визуального стиля, дизайн-системы или рекомендации по UI для нескольких технологических стеков | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Open Source | [MIT](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/LICENSE) |
| OpenSpec | Scenario | Анализ, предложение, реализация, проверка и архивирование. Проверьте CLI OpenSpec и профиль проверки | Пользователь явно выбрал OpenSpec или в проекте уже есть рабочая область OpenSpec | [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Open Source | [MIT](https://github.com/Fission-AI/OpenSpec/blob/main/LICENSE) |
| Vercel Agent Skills | Scenario / Production-risk | React Best Practices, Web Design Guidelines, Deploy to Vercel | Разработка на React или Next.js, проверка сайтов либо развёртывание на Vercel | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Open Source | [MIT](https://github.com/vercel-labs/agent-skills#license) |
| Cloudflare Skills | Scenario / Production-risk | Web Performance, `cf-cli`, Wrangler | Анализ производительности. Для новых проектов выбирайте cf, для существующих конфигураций Wrangler или по явному запросу используйте Wrangler | [cloudflare/skills](https://github.com/cloudflare/skills) | Open Source | [Apache-2.0](https://github.com/cloudflare/skills/blob/main/LICENSE) |
| Awesome GitHub Copilot | Scenario / Production-risk | Изучение кодовой базы, планирование рефакторинга, извлечение спецификаций, Harness Engineering, проверка операций с высоким риском | Явно выбран один предварительно проверенный навык для повышения качества разработки | [github/awesome-copilot](https://github.com/github/awesome-copilot) | Open Source | [MIT](https://github.com/github/awesome-copilot/blob/main/LICENSE) |
| Agent Skill Eval | Scenario | Аудит безопасности навыков, оценка возможностей, проверка условий запуска, поиск регрессий между версиями, оценка затрат на токены | Сравнение навыков. Нужен отдельный CLI skill-eval, для части проверок также Claude CLI | [aws-samples/sample-agent-skill-eval](https://github.com/aws-samples/sample-agent-skill-eval) | Open Source | [MIT-0](https://github.com/aws-samples/sample-agent-skill-eval/blob/main/LICENSE) |
| Sentry Agent Plugin | Production-risk | `sentry-get-started`, `sentry-instrument`, `sentry-debug-issue` | Согласованная настройка SDK, мониторинга или анализ ошибок | [getsentry/agent-plugin](https://github.com/getsentry/agent-plugin) | Open Source | [MIT](https://github.com/getsentry/agent-plugin/blob/main/LICENSE) / [Apache-2.0](https://github.com/getsentry/agent-plugin/blob/main/skills/sentry-get-started/SKILL.md) |
| Microsoft Skills | Scenario | `mcp-builder`, `azure-cosmos-db-py` | Разработка MCP-сервера или работа с Azure Cosmos DB на Python | [microsoft/skills](https://github.com/microsoft/skills) | Open Source | [MIT](https://github.com/microsoft/skills/blob/main/LICENSE) |
| Agent Toolkit for AWS | Scenario | `aws-sdk-python-usage`, `aws-sdk-js-v3-usage` | Выберите навык для используемого AWS SDK | [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | Open Source | [Apache-2.0](https://github.com/aws/agent-toolkit-for-aws/blob/main/LICENSE) |
| Playwright CLI | Scenario | `playwright-cli` | Действия в браузере, снимки экрана и генерация тестов. CLI и браузер устанавливаются отдельно | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-cli/blob/main/LICENSE) |
| Anthropic Skill Creator | Scenario | `skill-creator` | Создание и оценка навыков. Не подменяйте встроенный навык. Для проверки условий запуска нужен Claude CLI | [anthropics/skills](https://github.com/anthropics/skills) | Open Source | [Apache-2.0](https://github.com/anthropics/skills/blob/main/skills/skill-creator/LICENSE.txt) |

В столбце «Основные возможности» перечислены причины рекомендации. Полный набор функций репозитория может быть шире. В крупных коллекциях сообщества сначала выберите и проверьте конкретный навык. Не включайте всю коллекцию без разбора.

## Серверы MCP

| Проект | Категория | Когда рекомендовать | Репозиторий | Тип лицензии | Лицензия |
| --- | --- | --- | --- | --- | --- |
| Playwright MCP | Scenario | Длительная сессия браузера, пошаговое изучение страницы или отсутствие доступа к CLI | [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | Open Source | [Apache-2.0](https://github.com/microsoft/playwright-mcp/blob/main/LICENSE) |
| Chrome DevTools MCP | Scenario | Анализ трассировок производительности, сетевых запросов и ошибок консоли Chrome | [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Open Source | [BSD-3-Clause](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/LICENSE) |
| GitHub MCP Server | Scenario | Совместная работа с задачами GitHub Issues, запросами на слияние, ревью или GitHub Actions | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Open Source | [MIT](https://github.com/github/github-mcp-server/blob/main/LICENSE) |
| CodeGraph | Scenario | Анализ цепочек вызовов между файлами, оценка влияния изменений, изучение архитектуры или регулярный поиск по коду | [colbymchenry/codegraph](https://github.com/colbymchenry/codegraph) | Open Source | [MIT](https://github.com/colbymchenry/codegraph/blob/main/LICENSE) |
| Semgrep MCP Server | Scenario | Детерминированные проверки кода на дефекты, проблемы безопасности, раскрытие конфиденциальных данных и нарушения правил проекта | [semgrep/semgrep](https://github.com/semgrep/semgrep) | Open Source | [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) |
| Context7 | Scenario | Документация и примеры кода для текущей версии сторонней библиотеки | [upstash/context7](https://github.com/upstash/context7) | Open Source | [MIT](https://github.com/upstash/context7/blob/master/LICENSE) |
| Grafana MCP | Production-risk | Получение данных из рабочей среды по метрикам, журналам, трассировкам, оповещениям и событиям | [grafana/mcp-grafana](https://github.com/grafana/mcp-grafana) | Open Source | [Apache-2.0](https://github.com/grafana/mcp-grafana/blob/main/LICENSE) |
| SonarQube MCP Server | Scenario | Проверка качества кода, проблем безопасности и состояния Quality Gate в SonarQube | [SonarSource/sonarqube-mcp-server](https://github.com/SonarSource/sonarqube-mcp-server) | Source-Available | [Sonar-Source-Available-1.0](https://github.com/SonarSource/sonarqube-mcp-server/blob/master/LICENSE) |
| Sentry MCP Server | Production-risk | Поиск проблем, трассировок, релизов и данных проекта в Sentry | [getsentry/toolkit](https://github.com/getsentry/toolkit) | Source-Available | [FSL-1.1-Apache-2.0](https://github.com/getsentry/toolkit/blob/main/LICENSE.md) |
| DBHub | Production-risk | Контролируемые запросы только для чтения к PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, ClickHouse и SQLite | [bytebase/dbhub](https://github.com/bytebase/dbhub) | Open Source | [MIT](https://github.com/bytebase/dbhub/blob/main/LICENSE) |

### Обновление существующих проектов

- Поддержка [старого набора Sentry](https://github.com/getsentry/sentry-agent-skills) прекращена. Для новой установки выберите отдельный навык из `sentry-agent-plugin`. Лицензия [репозитория для распространения](https://github.com/getsentry/sentry-for-ai#distribution) — MIT, у трёх навыков из таблицы — Apache-2.0. Идентификатор `sentry-mcp` сохранён, код перенесён в Toolkit. Для локального stdio используйте `sentry mcp`. Обновление каталога сохраняет файлы фиксации версий и состояние сервисов.
- Вместо идентификаторов коллекций `microsoft-sdk-skills` и `aws-skills` выберите конкретные навыки из таблицы. Лицензия Anthropic применима только к выбранному навыку. CLI устанавливается отдельно.
- Начните с [режима чтения](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md) и минимального набора инструментов GitHub MCP. Используйте отдельный профиль браузера. В Chrome DevTools MCP параметр `--no-usage-statistics` отключает сбор статистики, а `--no-performance-crux` — отправку URL в CrUX. В [CodeGraph](https://github.com/colbymchenry/codegraph/blob/main/TELEMETRY.md) переменная `DO_NOT_TRACK=1` отключает телеметрию и проверку обновлений.

### Особенности лицензий Source-Available

- Текущая лицензия SonarQube MCP разрешает использование в целях, не связанных с конкуренцией. Она не входит в число одобренных OSI лицензий на открытое ПО.
- Sentry MCP сейчас использует FSL-1.1. Через два года после выпуска каждой версии её лицензия меняется на Apache-2.0.

### Требования к операциям с высоким риском

- Для Grafana, SonarQube и Sentry по умолчанию начинайте с учётных данных с минимальными правами и доступом только для чтения. Запись во внешние системы требует отдельного подтверждения.
- Для DBHub задайте доступ только на чтение на уровне СУБД, ограничьте число строк и время запроса. [Задача №349](https://github.com/bytebase/dbhub/issues/349) закрыта. Проверьте установленную версию и права.
- Context7 обращается к внешней службе документации. Запросы не должны содержать секретов, закрытого исходного кода или конфиденциальных деловых данных.

## Правила использования

1. Сначала учитывайте текущую цель пользователя, затем подтверждённые сведения из проекта. Явный выбор пользователя имеет приоритет.
2. Рекомендуйте и устанавливайте минимальный набор возможностей, достаточный для текущей задачи. Обилие компонентов в репозитории не служит основанием для установки или включения всех сразу.
3. Перед установкой повторно проверьте репозиторий, лицензию текущей версии, состояние поддержки и содержимое конкретного навыка или сервера MCP.
4. Для проектов Source-Available убедитесь, что предполагаемое использование соответствует ограничениям лицензии. При установке требуется явно принять лицензию, указав её точное название.
5. По умолчанию устанавливайте компоненты на уровне проекта. Глобальная установка предназначена только для личных инструментов, которые действительно должны действовать во всех проектах.
6. Установка не даёт права работать с учётными данными, записывать данные во внешние системы, читать данные из рабочей среды или выполнять операции с базой данных. Перед такими действиями получите явное подтверждение.

## Проверка каталога

Для проверки через сеть выполните команду ниже. Она проверит пути и заголовки лицензий в README в основных ветках и покажет SHA коммитов. Исходный код не извлекается в рабочее дерево и не запускается. Поддержку, условия лицензий и работоспособность проверяйте отдельно.

```sh
python -B scripts/check_catalog_sources.py
```
