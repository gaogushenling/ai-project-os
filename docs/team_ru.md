# Командная работа

[中文](./team.md) | [English](./team_en.md) | [日本語](./team_ja.md) | **Русский**

<a id="worktrees"></a>

## Параллельная работа и проверка

Увеличивайте `--attempt` при каждом новом запуске. Укажите `--owner` и `--event claim`, `delegate` или `takeover`. В итоге повторите номер и имя, опустив событие. Поздние ответы прошлых запусков остаются в истории. Перед нумерацией обновите инструменты всех участников.

С `--result pending` укажите `needs_input`, `needs_approval`, `paused` или `interrupted`. Откройте `board` для просмотра запросов. При отказе укажите задачу из цепочки зависимостей через `--return-to`. После исправления повторите проверку. Независимые задачи сохраняют результаты. Включите `--review-file` в `--file`. Нумерация строк начинается с 1. При изменении файла уточните место замечания.

Первая команда только читает Git. Для примера с CSV подставьте реальные файлы и результаты. Пересечение путей требует внимания. Инструмент не объединяет ветки, не запускает команды из записей и не выдаёт разрешений.

```sh
python scripts/aios.py worktrees --target ../project --format markdown
python scripts/aios.py handoff --target ../project --task EXPORT-1-review --attempt 2 --summary "Filter missing" --check "Downloaded CSV matches the filtered list" --result failed --return-to EXPORT-1-api --file api/export.py --file web/export.tsx --review-file api/export.py --line 1
python scripts/aios.py board --target ../project --plan examples/board.json --format markdown
```
