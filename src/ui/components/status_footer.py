"""Slim status footer: Audio / Whisper / AI status dots, respond, export, clear session, logs and scale."""

from __future__ import annotations

from typing import Callable, Mapping, Sequence, Tuple

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, get_status_style, scale_font

CLEAR_SESSION_CONFIRM = "Очистити сесію? Транскрипт, чат і файли контексту буде видалено."
CLEAR_SESSION_TITLE = "Очистити сесію"

# (status key, label) in display order; mirrors the React StatusFooter.
FOOTER_STATUSES: tuple[tuple[str, str], ...] = (
    ("audio", "Audio"),
    ("whisper", "Whisper"),
    ("gemini", "AI"),
)


def format_status_text(label: str, text: str) -> str:
    """Format a footer status entry, e.g. `Whisper: Готово`."""
    return f"{label}: {text or '—'}"


def status_dot_color(kind: str) -> str:
    """Return the dot color for a status kind (foreground of the matching status style)."""
    return get_status_style(kind)[1]


def format_audio_activity(active: bool, level: float = 0.0) -> Tuple[str, str]:
    """Return `(text, color)` for the live audio activity indicator."""
    if active:
        clamped = max(0.0, min(1.0, float(level)))
        text = f"● Аудіо {int(round(clamped * 100))}%" if clamped > 0.0 else "● Аудіо активне"
        return (text, COLORS["accent_live"])
    return ("○ Тиша", COLORS["text_muted"])


def format_logs_button_state(
    visible: bool,
    total_count: int,
    error_count: int,
) -> Tuple[str, str, str]:
    """Return `(label_text, fg_color, hover_color)` for the logs toggle button."""
    prefix = "logs ▾" if visible else "logs ▴"
    if error_count > 0:
        return (
            f"{prefix} ({total_count} • !{error_count})",
            COLORS["btn_error"],
            COLORS["btn_error_hover"],
        )
    return (
        f"{prefix} ({total_count})",
        COLORS["bg_transparent"],
        COLORS["btn_neutral_hover"],
    )


class StatusFooter(ctk.CTkFrame):
    """Footer with per-component status dots and the secondary session actions."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_manual_respond: Callable[[], None] | None = None,
        on_export: Callable[[], None] | None = None,
        on_clear_session: Callable[[], None] | None = None,
        on_toggle_logs: Callable[[], None] | None = None,
        on_open_scale: Callable[[], None] | None = None,
        statuses: Sequence[tuple[str, str]] = FOOTER_STATUSES,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["chip_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._scale = 1.0
        self._on_clear_session = on_clear_session
        self.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        left.grid(row=0, column=0, sticky="w", padx=SPACING["lg"], pady=SPACING["xs"])

        self._entries: dict[str, tuple[ctk.CTkLabel, ctk.CTkLabel, str]] = {}
        idle_color = status_dot_color("idle")
        for key, label in statuses:
            box = ctk.CTkFrame(left, fg_color=COLORS["bg_transparent"])
            box.pack(side="left", padx=(0, SPACING["xl"]))
            dot = ctk.CTkLabel(box, text="●", font=FONTS["caption"], text_color=idle_color, width=12)
            dot.pack(side="left", padx=(0, 3))
            text = ctk.CTkLabel(
                box,
                text=format_status_text(label, "—"),
                font=FONTS["caption"],
                text_color=COLORS["text_muted"],
            )
            text.pack(side="left")
            self._entries[key] = (dot, text, label)

        act_text, act_color = format_audio_activity(False, 0.0)
        self.audio_activity_label = ctk.CTkLabel(
            left,
            text=act_text,
            font=FONTS["caption"],
            text_color=act_color,
        )
        self.audio_activity_label.pack(side="left")

        right = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        right.grid(row=0, column=2, sticky="e", padx=SPACING["md"], pady=SPACING["xs"])

        def _flat_button(text: str, command: Callable[[], None] | None, width: int) -> ctk.CTkButton:
            button = ctk.CTkButton(
                right,
                text=text,
                width=width,
                height=24,
                corner_radius=SPACING["pill_radius"],
                font=FONTS["caption"],
                fg_color=COLORS["bg_transparent"],
                hover_color=COLORS["btn_neutral_hover"],
                text_color=COLORS["text_muted"],
                command=command,
            )
            button.pack(side="left", padx=SPACING["xs"])
            return button

        self.respond_button = _flat_button("Відповісти зараз", on_manual_respond, 118)
        self.respond_button.configure(state="disabled")
        self.export_button = _flat_button("export ▾", on_export, 76)
        self.clear_button = _flat_button("Очистити сесію", self._handle_clear, 118)
        self.logs_button = _flat_button("logs ▴ (0)", on_toggle_logs, 100)
        self.scale_button = _flat_button("Aa", on_open_scale, 40)

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale footer typography and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        font = scale_font(FONTS["caption"], clamped)
        for dot, text, _ in self._entries.values():
            dot.configure(font=font)
            text.configure(font=font)
        self.audio_activity_label.configure(font=font)
        for button in (
            self.respond_button,
            self.export_button,
            self.clear_button,
            self.logs_button,
            self.scale_button,
        ):
            button.configure(font=font)
        return clamped

    def set_pipeline_ready(self, ready: bool) -> None:
        """Enable or disable pipeline-dependent actions."""
        self.respond_button.configure(state="normal" if ready else "disabled")

    def set_audio_activity(self, active: bool, level: float = 0.0) -> None:
        """Update the live audio activity indicator."""
        text, color = format_audio_activity(active, level)
        self.audio_activity_label.configure(text=text, text_color=color)

    def update_statuses(self, statuses: Mapping[str, Mapping[str, str]]) -> None:
        """Update the status dots from `{key: {"text": ..., "kind": ...}}`."""
        for key, (dot, text_label, label) in self._entries.items():
            entry = statuses.get(key) or {}
            dot.configure(text_color=status_dot_color(entry.get("kind", "idle")))
            text_label.configure(text=format_status_text(label, entry.get("text", "—")))

    def update_logs_button(self, visible: bool, total_count: int, error_count: int) -> None:
        """Update the logs toggle label and error highlight."""
        text, fg_color, hover_color = format_logs_button_state(visible, total_count, error_count)
        self.logs_button.configure(text=text, fg_color=fg_color, hover_color=hover_color)

    def _handle_clear(self) -> None:
        if self._on_clear_session is not None:
            self._on_clear_session()
