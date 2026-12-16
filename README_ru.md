# AI Project OS

[中文](./README.md) | [English](./README_en.md) | [日本語](./README_ja.md) | **Русский**

**Тесты прошли. Вы изменили код без коммита. Как в новой сессии узнать, что пора повторить тесты?**

AI Project OS хранит правила, проверки и записи о задачах в Git. При смене ИИ видно, что изменилось после теста.

[Проверить в чате с ИИ][read-handoff]

## Попробуйте передать задачу локально

Три товара по 6 стоят 18. После теста заменили умножение сложением. Коммит тот же, но в корзине уже 9.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py benchmark
```

Git и Python 3.11+. Пример работает автономно, без модели и ключа.

[ai-project-os-3.4.0.zip][kit-zip] → Распакуйте архив и выполните `python scripts/aios.py benchmark` в распакованной папке.

| Изменение | Повторный тест | Сверка файлов |
| --- | --- | --- |
| Исправили только документацию | Успех | Без изменений |
| Изменили расчёт без коммита | Ошибка | Изменён `cart.py`. Повторить тест |
| Вернули расчёт и заменили ожидаемые 18 на 19 | Ошибка | Изменён `test_cart.py`. Повторить тест |

**В шести сценариях доверие к старой записи привело к трём ошибкам. Сверка файлов выявила все три.** Здесь тест запускается каждый раз. При передаче сверяются только выбранные файлы. Учитывайте и окружение.

Запустите `python scripts/aios.py demo`. Во [всех трёх примерах](./examples/README_ru.md) статус сменится с `partial` на `ready`, а новый процесс найдёт `DEMO-7`. [Не получилось?](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ru.md)

[Отчёт](./examples/reports/cart-ru.png) · [Пример лишней проверки на четырёх коммитах](./examples/history/README_ru.md)

[Испытать 6 сценариев](https://gaogushenling.github.io/ai-project-os/ru/) · [Что видят Codex и Copilot во вложенном репозитории?](./examples/cases/README_ru.md)

[![Повтор теста корзины и сверки файлов за 25 секунд](./docs/site/cart.gif)](https://gaogushenling.github.io/ai-project-os/ru/#home)

<details>
<summary>Проверьте свои файлы до настройки</summary>

В каталоге комплекта запустите команду и нажмите Enter для результата unchanged. Замените точку на корень проекта, а README.md на относительный путь к своему файлу. Сохраните правку до нажатия Enter, чтобы увидеть список changed_files.

```sh
python scripts/aios.py snapshot --target . --file README.md --interactive --lang ru
```

Команда только читает выбранные файлы. Она не пишет журнал и не запускает тесты. Зависимости и окружение проверьте отдельно. [Сравнение файлов между сеансами](./docs/getting-started_ru.md#snapshot)

</details>

## Подключите свой проект

**Уже есть AGENTS.md?** Сохраните правила проекта и добавьте к ним сведения о том, что проверяли в конкретной задаче. Предоставьте помощнику доступ к этому набору инструментов и целевому проекту и передайте ему запрос.

> Подключи AI Project OS к этому проекту. Сначала изучи правила проекта и границы репозиториев Git без записи файлов. Если ни я, ни проект не задали язык записей, сначала спроси меня «На каком языке вести журнал, память проекта и заметки для передачи задач? Китайский (по умолчанию), английский, японский или русский?» Дождись ответа перед записью. Покажи план, сохрани действующие правила и выполни только разрешённые действия. В конце запусти диагностику и проверь одну реальную задачу.

[Руководство по подключению](./docs/getting-started_ru.md) · [Навык уже установлен?](./docs/getting-started_ru.md#project-skill) · [Общие записи для разных клиентов](./docs/tools_ru.md)

<details>
<summary>Ручная настройка с предварительным просмотром</summary>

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

## Как сочетаются инструкции, память и навыки?

| Инструмент | Вопрос | Пример корзины |
| --- | --- | --- |
| AGENTS.md | Каковы правила? | Укажите обязательный тест перед сдачей. |
| Память чата | Почему так решили? | Сохраните контекст обсуждения. Доступ зависит от клиента. |
| Skill | Как повторить работу? | Используйте готовый сценарий поиска ошибок в расчёте. |
| AI Project OS | Какие файлы проверяли? | Сравните `cart.py` и `test_cart.py`, чтобы найти изменения для повторного теста. |

## Первая передача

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

## Ещё два эксперимента

- **Нужно ли заново проверять всё после каждого коммита?** Выполните `python scripts/aios.py case-study`, чтобы воспроизвести историю репозитория. Из девяти решений сравнение коммитов привело к шести лишним проверкам, а сверка файлов — к одной. Два утверждения зависели от одного файла. Нужен полный клон Git.
- **Хотите поделиться отчётом?** Выполните `python scripts/aios.py benchmark --html cart.html --lang ru` и откройте новый файл в браузере. Если файл уже есть, выберите другое имя.

[Диагностика](./docs/adoption_ru.md) · [Несколько репозиториев](./docs/workspace_ru.md) · [Обновление и откат](./docs/upgrade_ru.md) · [Навыки и серверы MCP](./references/recommended-integrations_ru.md)

[План проверки](./docs/feedback_ru.md) · [Журнал проверок](./docs/checks_ru.md) · [Оценка эффекта](./docs/outcomes_ru.md) · [Разбор результатов](./docs/review_ru.md) · [История изменений](./CHANGELOG_ru.md)

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 и новее · Базовые функции на стандартной библиотеке · [Apache-2.0](./LICENSE) · v3.4.0

## Для чего нужен проект

Каждый разработчик выбирает свои модели, редактор и инструменты. AI Project OS помогает использовать общие сведения о проекте в разных средах, отслеживать возможности и ограничения инструментов, сохранять исправления и передавать результаты проверок.

Для нескольких репозиториев одного продукта можно хранить общие правила в родительском каталоге. У каждого репозитория остаются свои правила и история Git. Инициализация создаёт восемь основных файлов и дополняет правила исключения. Данные проекта, маршруты и журналы сохраняются даже при `--force`. Если вы меняли файлы протокола, сначала просмотрите изменения командой `upgrade`.

<details>
<summary>Дополнительные инструменты и границы проверки</summary>

В `references/recommended-integrations.json` для каждого исходного репозитория есть одна рекомендация. Установка и включение выполняются только по запросу. Сначала проверьте источник, лицензию и путь назначения. По умолчанию навыки размещаются в `.agents/skills`, а настройки MCP в `.codex/config.toml`.

```sh
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

Валидатор сверяет установленные навыки и управляемые настройки с манифестом и файлом фиксации версий. Поиск секретов основан на эвристиках. Права на выполнение, загрузку инструкций в клиенте, состояние работающих систем и приёмку продукта нужно проверить отдельно.

</details>

Пробовали примеры A и B в Claude Code или Cursor? Кратко перескажите рекомендации для каждого примера в [#1](https://github.com/gaogushenling/ai-project-os/issues/1). Комментарии открыты для всех. Не публикуйте переписку.

Попробовали передать задачу? [Расскажите](https://github.com/gaogushenling/ai-project-os/issues/new?template=field-report_ru.md), какие инструменты использовали и что упустила следующая сессия. Не публикуйте конфиденциальные данные.

[Участие в проекте и обратная связь](./CONTRIBUTING_ru.md)

## Сообщество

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

[read-handoff]: https://gaogushenling.github.io/ai-project-os/ru/read-handoff/
[kit-zip]: https://github.com/gaogushenling/ai-project-os/releases/latest
