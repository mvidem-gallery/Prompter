"""Session exporters for Markdown, plain text, and JSON."""

from __future__ import annotations

import json
from pathlib import Path

from backend.session.store import SessionData


def export_markdown(session: SessionData) -> str:
    """Format a SessionData snapshot as Markdown."""
    lines = [
        f"# Сесія {session.session_id}",
        f"Створено: {session.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "",
        "## Транскрипт",
        "",
    ]
    if not session.transcripts:
        lines.append("_Транскрипт порожній._")
    else:
        for entry in session.transcripts:
            ts = entry.timestamp.strftime("%H:%M:%S")
            lines.append(f"- **[{ts}] {entry.speaker}:** {entry.text}")

    lines.extend(["", "## Відповіді асистента", ""])
    if not session.responses:
        lines.append("_Відповідей ще немає._")
    else:
        for idx, resp in enumerate(session.responses, start=1):
            ts = resp.timestamp.strftime("%H:%M:%S")
            lines.append(f"### Відповідь {idx} ({resp.model_name}, {ts})")
            lines.append("")
            lines.append(resp.text)
            lines.append("")

    lines.extend(["", "## AI Чат", ""])
    if not session.chat_messages:
        lines.append("_Повідомлень чату ще немає._")
    else:
        for msg in session.chat_messages:
            ts = msg.timestamp.strftime("%H:%M:%S")
            role_label = "Користувач" if msg.role == "user" else "Асистент"
            meta_parts: list[str] = []
            if msg.model_name:
                meta_parts.append(msg.model_name)
            if msg.cancelled:
                meta_parts.append("скасовано")
            meta = f" ({', '.join(meta_parts)})" if meta_parts else ""
            lines.append(f"### [{ts}] {role_label}{meta}")
            lines.append("")
            lines.append(msg.text)
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def export_text(session: SessionData) -> str:
    """Format a SessionData snapshot as plain text."""
    lines = [
        f"Сесія: {session.session_id}",
        f"Створено: {session.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "=" * 50,
        "ТРАНСКРИПТ:",
    ]
    if not session.transcripts:
        lines.append("(порожньо)")
    else:
        for entry in session.transcripts:
            ts = entry.timestamp.strftime("%H:%M:%S")
            lines.append(f"[{ts}] {entry.speaker}: {entry.text}")

    lines.extend(["", "=" * 50, "ВІДПОВІДІ АСИСТЕНТА:"])
    if not session.responses:
        lines.append("(порожньо)")
    else:
        for idx, resp in enumerate(session.responses, start=1):
            ts = resp.timestamp.strftime("%H:%M:%S")
            lines.append(f"[{idx}] {resp.model_name} ({ts}):")
            lines.append(resp.text)
            lines.append("-" * 30)

    lines.extend(["", "=" * 50, "AI ЧАТ:"])
    if not session.chat_messages:
        lines.append("(порожньо)")
    else:
        for msg in session.chat_messages:
            ts = msg.timestamp.strftime("%H:%M:%S")
            role_label = "Користувач" if msg.role == "user" else "Асистент"
            meta = f" ({msg.model_name})" if msg.model_name else ""
            suffix = " [скасовано]" if msg.cancelled else ""
            lines.append(f"[{ts}] {role_label}{meta}{suffix}:")
            lines.append(msg.text)
            lines.append("-" * 30)

    return "\n".join(lines).rstrip() + "\n"


def export_json(session: SessionData) -> str:
    """Serialize a SessionData snapshot as formatted JSON."""
    return json.dumps(session.to_dict(), ensure_ascii=False, indent=2) + "\n"


_FORMATTERS = {
    "md": export_markdown,
    "markdown": export_markdown,
    "txt": export_text,
    "text": export_text,
    "json": export_json,
}


def export_session(
    session: SessionData,
    output_path: str | Path,
    fmt: str | None = None,
) -> Path:
    """Export a SessionData snapshot to disk in Markdown, text, or JSON format."""
    target = Path(output_path)
    resolved_fmt = (fmt or target.suffix.lstrip(".") or "md").lower()
    formatter = _FORMATTERS.get(resolved_fmt)
    if formatter is None:
        raise ValueError(f"Непідтримуваний формат експорту: {resolved_fmt}")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(formatter(session), encoding="utf-8")
    return target
