# AI Project OS

[中文](./README.md) | [English](./README_en.md) | [日本語](./README_ja.md) | **Русский**

**Для кода — Git. Для ИИ — Project OS.**

AI Project OS хранит в Git правила, решения и опыт команды. Записи можно использовать в новом чате, с другой моделью или в другом инструменте.

[Старт](#start) · [Настройка](#setup) · [Задачи](#workflow) · [Тесты](#testing) · [CLI](#cli-reference) · [Открыть пример][desk]

| Функция | Что можно сделать |
| --- | --- |
| [Память][notes] | Сохранить решения, найти повторы и устаревшие записи |
| [Передача задач][relay] | Узнать по номеру, что пробовали и что осталось |
| [Опыт команды][improve] | Выявить частые ошибки и предложить правила или тесты |
| [Анализ проекта][profile] | Определить стек, зависимости и команды тестов |
| [Контекст][notes] | Отобрать фрагменты с учётом лимита токенов |
| [Skills][catalog] | Подобрать навыки и альтернативы под задачу и стек |
| [MCP][catalog] | Проверить версии, настройки и дублирующие функции |
| [Оценка][outcomes] | Оценить приёмку с первой попытки, повторы ошибок и точность передачи задач |

Сохраните `AGENTS.md`. [Настройка инструментов][tools]

<a id="start"></a>

## Быстрый старт

<details>
<summary>Демо · Git + Python 3.11+</summary>

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

Нужны Git и Python 3.11 или новее. После загрузки примеры работают без сети, модели и ключа API.

Можно также [скачать ai-project-os-4.0.0.zip][kit-zip]. Распакуйте архив и выполните последнюю строку в каталоге, где находится `scripts/aios.py`.

Утилита сохраняет задачу в [трёх временных проектах](./examples/README_ru.md) и находит `DEMO-7` в новом процессе. В каждом примере статус должен смениться с `partial` на `ready`. [Сообщить о проблеме](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ru.md)

Команда `python scripts/aios.py benchmark` повторно запускает тест корзины во временном репозитории. [Интерактивный пример](https://gaogushenling.github.io/ai-project-os/ru/) и [образец отчёта](./examples/reports/cart-ru.png) показывают, что произойдёт при изменении файла после проверки. Чтобы сохранить отчёт, выполните `python scripts/aios.py benchmark --html cart.html --lang ru` с новым именем файла.

Если у вас полная копия репозитория со всей историей, запустите `python scripts/aios.py case-study` для сравнения [реальных коммитов](./examples/history/README_ru.md).

</details>

В чате с доступом к проекту и GitHub напишите следующее.

> Изучи https://github.com/gaogushenling/ai-project-os и мой проект. Какие файлы оставить, добавить или изменить? Пока нужен только план.

[Настройка проекта](./docs/getting-started_ru.md)

Помощнику нужен доступ к файлам проекта. При смене инструмента проверьте, что он видит правила и записи.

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

Накапливайте знания о проекте, храните их под контролем версий и передавайте коллегам вместе с кодом.

| Что искать | Где в `docs/ai/` |
| --- | --- |
| Репозитории и команды | [project.json](./assets/project-os/docs/ai/project.json) |
| Причины ошибок и решения | [memory.json](./assets/project-os/docs/ai/memory.json) |
| Ход работы и результаты тестов | [logs/](./assets/project-os/docs/ai/logs/) |

Допустим, старый клиент выдавал ошибку, когда API заказов возвращал `null` вместо пустого списка. Команда исправила ответ на `[]`. Запишите причину и решение в `memory.json`, проверьте запись и включите её в тот же коммит, что и код.

В следующий раз попробуйте задать вопрос другому помощнику.

> Прочитай правила проекта и записи об исправлениях в API заказов. Что должен вернуть API, если заказов нет? Объясни почему и укажи источник. Пока не меняй код.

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

<a id="setup"></a>

## Настройка и поддержка

| Задача | Что можно сделать |
| --- | --- |
| [Первый запуск](./docs/getting-started_ru.md) | Посмотреть список изменений до записи файлов |
| [Язык записей](./docs/getting-started_ru.md) | Выбрать китайский, английский, японский или русский для журнала и передачи задач |
| [Проверка проекта](./docs/adoption_ru.md) | Найти недостающие инструкции, настройки и коммиты Git |
| [Смена помощника](./docs/tools_ru.md) | Использовать общие правила в Codex, Claude Code, Cursor и GitHub Copilot |
| [Несколько репозиториев](./docs/workspace_ru.md) | Узнать, к какому репозиторию относится файл и где запускать тесты |
| [Установка](./references/recommended-integrations_ru.md) | Установить только выбранный инструмент и записать источник и версию |
| [Сверка в разных ОС](./docs/workspace_ru.md) | Сравнить файлы Skill с учётом разных окончаний строк в Windows и Linux |
| [Архив](./docs/maintenance_ru.md) | Архивировать и восстанавливать записи по номеру, сохраняя основания |
| [Обновление и откат](./docs/upgrade_ru.md) | Сравнить шаблоны, сохранить записи и при необходимости вернуться к резервной копии |

Если репозиториев несколько, откройте [родительскую папку](./docs/workspace_ru.md). Если открыть только дочерний репозиторий, [некоторые помощники не увидят общие правила](./examples/cases/README_ru.md).

<a id="workflow"></a>

## Работа с ИИ

| Правило проекта | Что должен делать помощник |
| --- | --- |
| [Цель задачи](./SKILL_ru.md) | Уточнить границы работы, возможные сбои и критерии приёмки |
| [Разделение задач](./docs/feedback_ru.md) | Назначить одного ответственного за небольшие правки. Разделить независимые части и проверить общий результат. |
| [Предметная область](./docs/practice_ru.md) | Собрать термины, правила и источники в вики проекта, найти пробелы и расхождения в определениях |
| [Общий прогресс](./docs/protocol_ru.md#board) | При смене сеанса видны ответственные, критерии и препятствия по каждой задаче |
| [Локальная панель](./docs/team_ru.md#dashboard) | Откройте страницу без подключения к сети, чтобы увидеть исполнителей, препятствия и следующие шаги. |
| [Сравнение правил и откат](./docs/team_ru.md#trial) | Проверьте, стало ли меньше доработок и не выросли ли расходы после изменения правил. |
| [Процессы и доработка](./docs/team_ru.md#flow) | Выберите шаблон для новой функции, исправления, рефакторинга или ревью. Повторяйте только затронутые этапы. |
| [Параллельная работа и проверка](./docs/team_ru.md#worktrees) | Найдите общие файлы в рабочих деревьях и верните замечания исполнителю. |
| [Повторные сбои](./docs/practice_ru.md) | Сопоставить ошибки, отделить факты от гипотез и избежать повторного запуска в тех же условиях |
| [Дополнительные интеграции](./docs/practice_ru.md) | Найти места вызова в готовом индексе CodeGraph или получить напоминание о незавершённых задачах в начале и конце сеанса |
| [Выбор материалов](./docs/maintenance_ru.md) | Подобрать материалы для разработки, ревью, тестов или эксплуатации и учесть обязательные правила |
| [Разногласия](./SKILL_ru.md) | Сверить даты изменений в коде, документах и записях, сохранить действующие ограничения |
| [Права](./docs/getting-started_ru.md) | Отдельно проверить разрешение на выпуск или изменение базы данных. Старые записи не дают прав. |
| [Отчёт о работе](./SKILL_ru.md) | Разделить изменения кода, результаты проверок и то, что удалось сделать пользователю |

<a id="testing"></a>

## Разработка и тесты

| Задача | Что можно сделать |
| --- | --- |
| [Сверка файлов](./docs/getting-started_ru.md#snapshot) | Сравнить выбранные файлы ещё до настройки, в том числе до коммита |
| [План тестов](./docs/feedback_ru.md) | По изменениям кода определить, какие функции, API и граничные случаи проверить |
| [Перед запуском](./docs/checks_ru.md) | Проверить лимиты времени и требования к среде |
| [Журнал тестов](./docs/checks_ru.md) | Сохранить результаты команд, включая первую ошибку даже после удачного повтора |
| [Сверка задачи](./docs/feedback_ru.md) | Проверить файлы и зависимости из отчёта и узнать, что проверить ещё раз |
| [Первая проверка](./docs/review_ru.md) | Свести первые результаты из разных репозиториев отдельно от повторных попыток |
| [Парные замеры](./examples/README_ru.md) | Сравнить время, расход токенов и число ручных правок по данным двух серий запусков |
| [История кода](./examples/history/README_ru.md) | На примере открытых коммитов проверить, когда нужно заново запустить тесты |
| [Отчёты](./docs/maintenance_ru.md) | Создать локальные HTML-отчёты о настройке, проверках и динамике результатов |

<a id="cli-reference"></a>

<details>
<summary>Справочник команд · Найти команду по задаче</summary>

В каталоге комплекта выполните `python scripts/aios.py --help`. Параметры отдельной команды можно посмотреть с помощью `python scripts/aios.py memory --help`.

| Задача | Команды |
| --- | --- |
| Изучить проект | `detect` `profile` `workspace` |
| Подключить инструменты | `init` `bridge` |
| Проверить и обновить | `doctor` `validate` `upgrade` |
| Найти материалы | `context` `focus` |
| Проверить записи | `memory` |
| Передать задачу | `handoff` `resume` `relay` `board` |
| Локальная панель | `dashboard` `events` |
| Сравнение правил и откат | `trial` |
| Процессы и доработка | `flow` |
| Параллельная работа и проверка | `worktrees` |
| Знания и разбор ошибок | `knowledge` `learn` |
| Дополнительные инструменты | `graph` `hook` |
| Выбрать и установить | `catalog` `recommend` `install` |
| Сверить версии | `portable-locks` |
| Составить план и проверить | `snapshot` `plan` `preflight` `feedback` |
| Записать результаты | `capture` `observe` |
| Сверить задачи и репозитории | `first-attempts` `recovery-check` |
| Измерить эффект | `metrics` `insights` |
| Запустить примеры | `demo` `benchmark` `case-study` |
| Проверить комплект | `check` |

</details>

<details>
<summary>Что ещё нужно проверить</summary>

| Область | Ограничения |
| --- | --- |
| Поиск | Сканирование охватывает два уровня ниже корня. Команды нужно проверить на практике. |
| Память и правила | Вы решаете, какие записи объединить и какие правки закрепить в правилах. |
| Skill и MCP | Проверки опираются на локальные данные. Последние версии и доступность сервисов проверяйте отдельно. |
| Задачи и метрики | Сверяются только указанные файлы. Для оценки экономии времени и токенов нужны ваши замеры. |

</details>

[Устранение проблем](./docs/adoption_ru.md) · [Обновление и откат](./docs/upgrade_ru.md) · [История изменений](./CHANGELOG_ru.md) · [Участие в проекте](./CONTRIBUTING_ru.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 и новее · Базовые функции на стандартной библиотеке · [Apache-2.0](./LICENSE) · v4.0.0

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

[desk]: https://gaogushenling.github.io/ai-project-os/ru/workbench/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
[profile]: ./docs/adoption_ru.md
[notes]: ./docs/maintenance_ru.md
[relay]: ./docs/protocol_ru.md
[catalog]: ./references/recommended-integrations_ru.md
[improve]: ./docs/workspace_ru.md
[outcomes]: ./docs/outcomes_ru.md
[tools]: ./docs/tools_ru.md
