"""Localized prose for project facts and daily handoffs. Keep protocol fields portable."""
from __future__ import annotations

import json
from pathlib import Path

if __package__:
    from ._common import plain_target
else:
    from _common import plain_target


# The existing English assets remain the source for the English edition.
ROOT = Path(__file__).resolve().parents[1]
ENGLISH_LOG = Path("assets/project-os/docs/ai/logs/{{date}}.md")
LOGS = {
    "zh": (
        "AI 操作日志",
        "只记录有助于接手或复验的证据，包括目标、改动文件、验证命令及退出码、记忆更新、未验证项和剩余风险。"
        "不要保存聊天原文或机密信息。",
        "需要续办时，沿用同一任务编号，每项决定单独写一行。",
        "状态 | 版本或环境 | 证据 | 待办与下一位负责人",
        "操作记录",
    ),
    "ja": (
        "AI 操作ログ",
        "引き継ぎや再検証に役立つ情報だけを記録します。目的、変更ファイル、検証コマンドと終了コード、"
        "メモリの更新、未検証の項目、残るリスクを含めます。会話の全文や機密情報は残さないでください。",
        "作業を引き継ぐときは同じタスク ID を使い、決定事項を 1 行ずつ記録します。",
        "状態 | バージョンまたは環境 | 根拠 | 残作業と次の担当者",
        "記録",
    ),
    "ru": (
        "Журнал работы ИИ",
        "Сохраняйте только сведения, нужные для продолжения работы или проверки. Укажите цель, изменённые файлы, "
        "команды проверки и коды выхода, обновления памяти, непроверенные пункты и оставшиеся риски. "
        "Не сохраняйте переписку и секретные данные.",
        "При передаче работы сохраняйте идентификатор задачи и записывайте каждое решение с новой строки.",
        "статус | версия или среда | подтверждение | что осталось и кто продолжит",
        "Записи",
    ),
}

PROJECT = {
    "zh": (
        "说明产品用途和目标用户",
        "列出交付前至少要完成的验证",
        ["生产环境变更", "破坏性数据操作", "处理凭据或密钥"],
    ),
    "ja": (
        "製品の目的と利用者を説明する",
        "引き渡し前に最低限必要な検証を定める",
        ["本番環境の変更", "データを破壊する操作", "認証情報や機密情報の取り扱い"],
    ),
    "ru": (
        "опишите продукт и его пользователей",
        "укажите обязательные проверки перед сдачей работы",
        ["изменения в производственной среде", "операции, ведущие к потере данных", "работа с учётными и секретными данными"],
    ),
}


def log_text(date: str, lang: str) -> str:
    """Render the same header at initialization and on the first handoff of a later day."""
    if lang == "en":
        text = plain_target(ROOT, ENGLISH_LOG).read_text(encoding="utf-8")
        return text.replace("{{date}}", date).rstrip("\n") + "\n"
    if lang not in LOGS:
        raise ValueError("Unsupported record language")
    title, scope, instruction, fields, entries = LOGS[lang]
    return (f"# {title} — {date}\n\n{scope}\n\n"
            f"{instruction}\n\n`- [handoff:TASK-ID] {fields}`\n\n## {entries}\n")


def project_text(text: str, lang: str) -> str:
    """Translate only the kit's example prose, before the caller substitutes the project name."""
    data = json.loads(text)
    data["record_language"] = lang
    if lang != "en":
        if lang not in PROJECT:
            raise ValueError("Unsupported record language")
        summary, gate, confirm = PROJECT[lang]
        data["project"]["summary"] = f"TODO: {summary}"
        data["quality_gates"] = [f"TODO: {gate}"]
        data["confirm_before"] = confirm
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
