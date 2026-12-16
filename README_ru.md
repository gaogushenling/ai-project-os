# AI Project OS

[中文](./README.md) | [English](./README_en.md) | [日本語](./README_ja.md) | **Русский**

**Продолжайте работу в новом сеансе с того места, где остановились.** Храните в Git правила проекта, команды тестирования и результаты проверок. Следующий разработчик или ИИ-агент сможет выяснить, что уже сделано и что осталось проверить.

[![CI](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml/badge.svg)](https://github.com/gaogushenling/ai-project-os/actions/workflows/ci.yml) · Python 3.11 и новее · Базовые функции на стандартной библиотеке · [Apache-2.0](./LICENSE)

[Начало работы](./docs/getting-started_ru.md) · [Три примера](./examples/README_ru.md) · [Настройка клиентов](./docs/tools_ru.md) · [История изменений](./CHANGELOG_ru.md) · [Протокол v1](./docs/protocol_ru.md) · [Пример из истории проекта](./examples/history/README_ru.md)

[Поиск по разделам, проверка границ репозиториев и перенос хешей](./docs/workspace_ru.md) · [Измерение результатов реальных задач](./docs/outcomes_ru.md) · [Сравнение двух периодов](./docs/review_ru.md) · v3.1.0

## Попробуйте передать задачу локально

Понадобятся Git и Python. После клонирования демонстрация работает во временных каталогах без подключения к сети. Модель и ключ API не нужны.

```sh
git clone https://github.com/gaogushenling/ai-project-os.git
cd ai-project-os
python scripts/aios.py demo
```

| Сценарий | Вопрос | Признак успеха |
| --- | --- | --- |
| Один репозиторий | Будут ли правила доступны в новом клоне? | Диагностика находит общие файлы в истории Git. |
| Несколько репозиториев | Как использовать общие правила для API и веб-клиента? | В индексе родительского репозитория нет кода дочерних проектов и ссылок Git на них. |
| Существующий проект | Можно ли сохранить действующие правила? | Диагностика выявляет недостающую ссылку на инструкции. При её добавлении исходный текст сохраняется побайтно. |

Во всех трёх строках должно появиться `partial -> ready`. Кроме того, новый процесс должен найти запись именно для `DEMO-7` среди похожих номеров и сохранить требования к возобновлению работы и проверке результата. [Как устроены проверки и как оценить эффект в работе](./examples/README_ru.md)

**В прошлой сессии тесты прошли. Можно ли по-прежнему доверять результату?** Временный репозиторий содержит тест корзины. Команда по очереди меняет документацию, расчёт суммы и тест. Откройте `cart.html`, чтобы увидеть, почему даже при исправной настройке может потребоваться повторная проверка.

```sh
python scripts/aios.py benchmark --html cart.html
```

Язык по умолчанию — китайский. Для русского добавьте `--lang ru`, для английского `--lang en`, для японского `--lang ja`. Укажите новое имя файла. Тест выполняется в демонстрационном проекте. При передаче работы сохраняются заявленный результат и хеши выбранных файлов.

<details>
<summary>Посмотреть отчёт в момент воспроизведения ошибки</summary>

![Посмотреть отчёт в момент воспроизведения ошибки](./examples/reports/cart-ru.png)

</details>

Выполните `python scripts/aios.py demo --packet`, чтобы получить пакет из временного проекта. При передаче задачи `relay` покажет последнюю проверку, причины решений, неудачные попытки, следующий шаг и актуальные требования.

[Проверка условий и учёт первых попыток](./docs/checks_ru.md) · Попробуйте локальный пример и запишите результат согласованной проверки.

[План проверок и передача работы](./docs/feedback_ru.md) · Определите следующий шаг по фактическим результатам и текущим данным.

## Сравнение двух периодов

Выберите одну проблему из наблюдений, добавьте проверку и сравните следующий период по тем же правилам.

```sh
python scripts/aios.py insights --demo --days 2 --minimum 1 --html outcomes.html --lang ru
```

[Анализ результатов по периодам](./docs/review_ru.md)

## Подключение к своему проекту

Предоставьте ИИ-агенту этот репозиторий и целевой проект. Скопируйте следующий запрос.

> Подключи AI Project OS к этому проекту. Сначала изучи правила проекта и границы репозиториев Git без записи файлов. Если ни я, ни проект не задали язык записей, сначала спроси меня «На каком языке вести журнал, память проекта и заметки для передачи задач? Китайский (по умолчанию), английский, японский или русский?» Дождись ответа перед записью. Покажи план, сохрани действующие правила и выполни только разрешённые действия. В конце запусти диагностику и проверь одну реальную задачу.

Для ручной настройки выполните команды из корня набора инструментов. Замените `../notes` путём к корню своего проекта. Первые две команды только читают данные.

```sh
python scripts/aios.py detect --target ../notes
python scripts/aios.py init --target ../notes --dry-run
```

Проверьте границы проекта, затем выполните инициализацию и диагностику.

```sh
python scripts/aios.py init --target ../notes --interactive
python scripts/aios.py doctor --target ../notes
```

При первом запуске `init --interactive` в новом проекте выберите язык записей, затем просмотрите план и подтвердите запись. Выбор сохраняется в поле `record_language` файла `docs/ai/project.json` для следующих сеансов. В скриптах язык можно задать параметром `--lang zh`, `--lang en`, `--lang ja` или `--lang ru`.

При первом запуске статус `partial` ожидаем. Проверьте команды, рабочие каталоги и критерии приёмки в `docs/ai/project.json`, а также ссылки на инструкции. Зафиксируйте проверенные файлы в Git по правилам проекта и повторите диагностику. Статус `ready` означает, что локальные файлы и история Git прошли проверку. Откройте новый сеанс в клиенте и попросите его назвать команду запуска тестов и источник этой информации.

## Повседневная работа

Откройте корневой каталог с общими правилами и сформулируйте задачу как обычно. Например, «Продолжи APP-1, проверь результаты тестов и скажи, что осталось сделать». Команды ниже показывают данные без изменений. Для выбора маршрута используются английские ключевые слова из стандартного шаблона.

```sh
python scripts/aios.py relay --target ../notes --task APP-1 --route verify
python scripts/aios.py resume --target ../notes --task APP-1
python scripts/aios.py context --target ../notes --task "resume APP-1 and test"
python scripts/aios.py memory --target ../notes --review
python scripts/aios.py profile --target ../notes
python scripts/aios.py recommend --target ../notes --task "browser test" --limit 3
python scripts/aios.py upgrade --target ../notes --dry-run
```

Команда `recommend` локально проверяет зависимости, заявленные инструменты и зафиксированные версии. По умолчанию она предлагает до трёх вариантов с пояснениями и альтернативами. Перед повторным использованием результата [запишите входные файлы и проверьте изменения](./docs/maintenance_ru.md).

| Задача | Руководство |
| --- | --- |
| Найти сведения о проекте, источники команд и пробелы в настройке | [Поиск и диагностика](./docs/adoption_ru.md) |
| Использовать общие инструкции в Codex, Claude Code, Cursor и GitHub Copilot | [Добавление ссылок и проверка клиента](./docs/tools_ru.md) |
| Оценить объём контекста, архивировать или восстановить записи | [Контекст и память](./docs/maintenance_ru.md) |
| Обновить протокол с сохранением местных правок | [Обновление, конфликты и откат](./docs/upgrade_ru.md) |
| Выбрать дополнительные навыки или серверы MCP | [Каталог и лицензии](./references/recommended-integrations_ru.md) |

## Для чего нужен проект

Каждый разработчик выбирает свои модели, редактор и инструменты. AI Project OS помогает использовать общие сведения о проекте в разных средах, отслеживать возможности и ограничения инструментов, сохранять исправления и передавать результаты проверок.

Для нескольких репозиториев одного продукта можно хранить общие правила в родительском каталоге. У каждого репозитория остаются свои правила и история Git. Инициализация создаёт восемь основных файлов и дополняет правила исключения. Данные проекта, маршруты и журналы сохраняются даже при `--force`. Если вы меняли файлы протокола, сначала просмотрите изменения командой `upgrade`.

<details>
<summary>Дополнительные инструменты и границы проверки</summary>

В `references/recommended-integrations.json` для каждого исходного репозитория есть одна рекомендация. Установка и включение выполняются только по запросу. Сначала проверьте источник, лицензию и путь назначения. По умолчанию навыки размещаются в `.agents/skills`, а настройки MCP в `.codex/config.toml`.

```sh
python scripts/list_recommended_integrations.py
python scripts/install_project_integration.py --help
python scripts/aios.py validate --target ../notes --strict
```

Валидатор сверяет установленные навыки и управляемые настройки с манифестом и файлом фиксации версий. Поиск секретов основан на эвристиках. Права на выполнение, загрузку инструкций в клиенте, состояние работающих систем и приёмку продукта нужно проверить отдельно.

</details>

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
