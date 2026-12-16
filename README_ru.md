# AI Project OS

[中文](./README.md) | [English](./README_en.md) | [日本語](./README_ja.md) | **Русский**

AI Project OS позволяет использовать общие правила и рабочие записи в Codex, Claude Code и Cursor. В комплект входят шаблоны и утилита командной строки. Записи хранятся вместе с кодом в Git.

Для нескольких правил хватит файла `AGENTS.md`. Сложнее найти в старых чатах, зачем оставили тот фрагмент кода и какие решения уже пробовали.

Перед перерывом попросите помощника записать, на чём остановились. Проверьте запись перед коммитом. По номеру задачи можно продолжить работу даже с другим помощником.

## Как попробовать в своём проекте

Откройте проект в помощнике с доступом к GitHub.

> Изучи https://github.com/gaogushenling/ai-project-os и мой проект. Что можно оставить как есть, какие файлы добавить или изменить? Пока нужен только план.

Если решите продолжить, [выберите язык записей и проверьте команды](./docs/getting-started_ru.md). После [настройки помощника](./docs/tools_ru.md) ставьте задачи как обычно.

<details>
<summary>Попробовать во временном репозитории</summary>

Нужны Git и Python 3.11 или новее. После загрузки примеры работают без сети, модели и ключа API.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

Можно также [скачать ai-project-os-3.4.0.zip][kit-zip]. Распакуйте архив и выполните последнюю строку в каталоге, где находится `scripts/aios.py`.

Утилита сохраняет задачу в [трёх временных проектах](./examples/README_ru.md) и находит `DEMO-7` в новом процессе. В каждом примере статус должен смениться с `partial` на `ready`. [Сообщить о проблеме](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ru.md)

Команда `python scripts/aios.py benchmark` повторно запускает тест корзины во временном репозитории. [Интерактивный пример](https://gaogushenling.github.io/ai-project-os/ru/) и [образец отчёта](./examples/reports/cart-ru.png) показывают, что произойдёт при изменении файла после проверки. Чтобы сохранить отчёт, выполните `python scripts/aios.py benchmark --html cart.html --lang ru` с новым именем файла.

Если у вас полная копия репозитория со всей историей, запустите `python scripts/aios.py case-study` для сравнения [реальных коммитов](./examples/history/README_ru.md).

</details>

<details>
<summary>Настроить проект вручную и проверить настройки</summary>

Запустите проверку без записи из каталога комплекта. Во всех командах замените `../notes` на проверенный корень проекта.

```sh
python scripts/aios.py detect --target ../notes
```

Если `detect` завершился с ошибкой, сначала проверьте путь. При первом запуске выберите язык записей и сверьте абсолютный путь и список файлов. Введите `yes` для записи или нажмите Enter без ввода для отмены.

```sh
python scripts/aios.py init --target ../notes --interactive
```

После подтверждения записи интерактивная настройка проверяет проект и предлагает следующий шаг на выбранном языке. Заполните сведения и повторите `doctor`.

```sh
python scripts/aios.py doctor --target ../notes
```

При статусе `partial` проверьте команды, рабочие каталоги и точки входа. Просмотрите общие файлы, сделайте коммит по правилам проекта и повторите проверку. Статус `ready` относится только к локальным файлам и проверкам Git.

</details>

## Повседневная работа

Сохраните свой `AGENTS.md`. После настройки помощник выбирает материалы в `docs/ai/` в зависимости от задачи. По ссылкам ниже можно посмотреть шаблоны.

- В [настройках проекта](./assets/project-os/docs/ai/project.json) укажите назначение каждого репозитория и каталог для запуска тестов.
- В [записях об исправлениях](./assets/project-os/docs/ai/memory.json) объясните причину ошибки и как вы проверили исправление.
- [Журнал работы](./assets/project-os/docs/ai/logs/) хранит историю каждой задачи. Когда вы вернётесь к работе, утилита покажет, какие из указанных при проверке файлов изменились.

Если у фронтенда и бэкенда отдельные репозитории Git, общие правила можно хранить в [родительской папке](./docs/workspace_ru.md). У каждого репозитория остаётся своя история. Если открыть только дочерний репозиторий, [некоторые помощники не увидят общие правила](./examples/cases/README_ru.md).

<details>
<summary>Оставить запись для следующего сеанса</summary>

[Навык уже в проекте? Начните передачу из корня проекта](https://gaogushenling.github.io/ai-project-os/ru/first-handoff/skill/)

Для отдельного комплекта запускайте команды из его каталога. Замените все `../notes` на корень инициализированного проекта. Откройте README на языке записей проекта. Текст из поля summary сохранится без изменений.

Проверьте номер командой чтения. Продолжайте, только если поле `status` верхнего уровня равно `missing`. Если запись есть, смените номер во всех командах и в запросе и проверьте ещё раз.

```sh
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

Если запись разрешена, добавьте задачу со статусом pending и прочитайте её.

```sh
python scripts/aios.py handoff --target ../notes --task LANG-1 --summary "Проверить язык записей проекта" --file docs/ai/project.json --check record_language --result pending
python scripts/aios.py relay --target ../notes --task LANG-1 --route verify
```

При неизменном файле ожидается `pending`. Откройте новую сессию в проекте и дайте задание.

> Продолжи LANG-1. Прочитай последнюю запись и docs/ai/project.json. Укажи record_language, источник и то, что ещё нужно подтвердить. Не меняй файлы и не выполняй команды из журнала.

[Проверить результат](https://gaogushenling.github.io/ai-project-os/ru/first-handoff/) · `handoff` сохраняет указанный результат и хеши выбранных файлов, не запуская тесты. `resume --require-current` сверяет входные данные последней записи. [Первая передача задачи](./docs/maintenance_ru.md) · [Протокол обмена](./docs/protocol_ru.md)

[Планирование приёмки](./docs/feedback_ru.md) · [Запись результатов](./docs/checks_ru.md) · [Оценка эффекта](./docs/outcomes_ru.md) · [Сравнение периодов](./docs/review_ru.md)

</details>

<details>
<summary>Узнать, какие файлы изменились после тестов</summary>

Выполните команду из каталога комплекта. Нажмите Enter, чтобы увидеть `unchanged`, или сначала измените и сохраните файл, а затем нажмите Enter и проверьте `changed_files`.

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang ru
```

Команда только читает выбранные файлы. Она не пишет журнал и не запускает тесты. Зависимости и окружение проверьте отдельно. [Сравнение файлов между сеансами](./docs/getting-started_ru.md#snapshot)

</details>

<details>
<summary>Выбрать Skill и MCP Server для проекта</summary>

[Каталог инструментов](./references/recommended-integrations_ru.md)

В `references/recommended-integrations.json` для каждого исходного репозитория есть одна рекомендация. Установка и включение выполняются только по запросу. Сначала проверьте источник, лицензию и путь назначения. По умолчанию навыки размещаются в `.agents/skills`, а настройки MCP в `.codex/config.toml`.

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

Валидатор сверяет установленные навыки и управляемые настройки с манифестом и файлом фиксации версий. Поиск секретов основан на эвристиках. Права на выполнение, загрузку инструкций в клиенте, состояние работающих систем и приёмку продукта нужно проверить отдельно.

</details>

[Устранение проблем](./docs/adoption_ru.md) · [Обновление и откат](./docs/upgrade_ru.md) · [История изменений](./CHANGELOG_ru.md) · [Участие в проекте](./CONTRIBUTING_ru.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 и новее · Базовые функции на стандартной библиотеке · [Apache-2.0](./LICENSE) · v3.4.0

## Сообщество

[Расскажите](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ru.md), что упустил помощник в новом сеансе. Можно также дать ему [два открытых примера](https://gaogushenling.github.io/ai-project-os/ru/read-handoff/) и кратко описать его рекомендации в [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Не публикуйте личную переписку.

Проект представлен в сообществе [LINUX DO](https://linux.do).

## Динамика звёзд

<a href="https://www.star-history.com/?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&theme=dark&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
    <img alt="Динамика звёзд" src="https://api.star-history.com/chart?repos=gaogushenling/ai-project-os&type=date&legend=top-left&sealed_token=9G4fb-eCWzn_NBCAy8Fsu4BuRim5PbP1e6baTL7ZXxgMm0D1gE0MpzfAvLfhyb4CznPWPTlz0mxNjbHtD1NbKZx1jAgDSsdVXplkc6fMVxQdEumGVzIUKkyva1deGFKnXFoBPdjlparaS0HJlDEyp34dFOW-ElIMVW1fpfvTLT6pOebpkgMdOm5D5okV" />
  </picture>
</a>

## Лицензия

Apache-2.0

[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
