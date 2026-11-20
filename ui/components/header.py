"""Header bar component displaying app title, subtitle, and process status pills."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Sequence, Tuple

import customtkinter as ctk

from ui.theme import (
    COLORS,
    FONTS,
    SPACING,
    STATUS_STYLES,
    clamp_widget_scale,
    get_status_style,
    scale_font,
)


@dataclass(frozen=True)
class StatusSpec:
    """Definition of a single status pill in the header."""

    key: str
    title: str
    initial_text: str = "Ініціалізація..."


DEFAULT_STATUS_SPECS: tuple[StatusSpec, ...] = (
    StatusSpec(key="audio", title="Динаміки"),
    StatusSpec(key="whisper", title="Whisper"),
    StatusSpec(key="gemini", title="Gemini"),
)


def format_pill_text(title: str, status_text: str) -> str:
    """Format the label text for a status pill."""
    return f"{title}: {status_text or '—'}"


def format_audio_activity(active: bool, level: float = 0.0) -> Tuple[str, str, str]:
    """Return `(text, bg_color, fg_color)` for the live audio activity indicator."""
    if active:
        clamped = max(0.0, min(1.0, float(level)))
        text = f"● Аудіо {int(round(clamped * 100))}%" if clamped > 0.0 else "● Аудіо активне"
        return (text, STATUS_STYLES["ok"][0], COLORS["accent_live"])
    return ("○ Тиша", COLORS["bg_pill_idle"], COLORS["text_muted"])


class HeaderBar(ctk.CTkFrame):
    """Top header with application title, audio activity indicator, and status pills."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "Prompter — AI Assistant",
        subtitle: str = "  •  живий транскрипт і Gemini чат",
        status_specs: Sequence[StatusSpec] = DEFAULT_STATUS_SPECS,
        on_settings_click: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._scale = 1.0
        self.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        title_box.grid(row=0, column=0, sticky="w", padx=SPACING["xxl"], pady=SPACING["md"])

        self.title_label = ctk.CTkLabel(
            title_box,
            text=title,
            font=FONTS["title"],
        )
        self.title_label.pack(side="left")

        self.subtitle_label: ctk.CTkLabel | None = None
        if subtitle:
            self.subtitle_label = ctk.CTkLabel(
                title_box,
                text=subtitle,
                font=FONTS["subtitle"],
                text_color=COLORS["text_muted"],
            )
            self.subtitle_label.pack(side="left", padx=(SPACING["sm"], 0))

        right_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        right_box.grid(row=0, column=1, sticky="e", padx=SPACING["xl"], pady=SPACING["md"])

        act_text, act_bg, act_fg = format_audio_activity(False, 0.0)
        self.audio_activity_pill = ctk.CTkFrame(
            right_box,
            corner_radius=SPACING["pill_radius"],
            fg_color=act_bg,
        )
        self.audio_activity_pill.grid(row=0, column=0, padx=SPACING["xs"])
        self.audio_activity_label = ctk.CTkLabel(
            self.audio_activity_pill,
            text=act_text,
            font=FONTS["pill"],
            text_color=act_fg,
            padx=SPACING["pill_padx"],
            pady=SPACING["pill_pady"],
        )
        self.audio_activity_label.pack()

        self._pills: dict[str, tuple[ctk.CTkFrame, ctk.CTkLabel, str]] = {}
        idle_bg, idle_fg = get_status_style("idle")
        for idx, spec in enumerate(status_specs, start=1):
            pill = ctk.CTkFrame(
                right_box,
                corner_radius=SPACING["pill_radius"],
                fg_color=idle_bg,
            )
            pill.grid(row=0, column=idx, padx=SPACING["xs"])
            label = ctk.CTkLabel(
                pill,
                text=format_pill_text(spec.title, spec.initial_text),
                font=FONTS["pill"],
                text_color=idle_fg,
                padx=SPACING["pill_padx"],
                pady=SPACING["pill_pady"],
            )
            label.pack()
            self._pills[spec.key] = (pill, label, spec.title)

        self.settings_button: ctk.CTkButton | None = None
        if on_settings_click is not None:
            self.settings_button = ctk.CTkButton(
                right_box,
                text="Налаштування",
                width=120,
                height=28,
                font=FONTS["label"],
                fg_color=COLORS["btn_neutral"],
                hover_color=COLORS["btn_neutral_hover"],
                command=on_settings_click,
            )
            self.settings_button.grid(
                row=0,
                column=len(status_specs) + 1,
                padx=(SPACING["md"], 0),
            )

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale header typography and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        self.title_label.configure(font=scale_font(FONTS["title"], clamped))
        if self.subtitle_label is not None:
            self.subtitle_label.configure(font=scale_font(FONTS["subtitle"], clamped))
        pill_font = scale_font(FONTS["pill"], clamped)
        self.audio_activity_label.configure(font=pill_font)
        for _, label, _ in self._pills.values():
            label.configure(font=pill_font)
        if self.settings_button is not None:
            self.settings_button.configure(font=scale_font(FONTS["label"], clamped))
        return clamped

    def set_audio_activity(self, active: bool, level: float = 0.0) -> None:
        """Update the live audio activity indicator pill."""
        text, bg, fg = format_audio_activity(active, level)
        self.audio_activity_pill.configure(fg_color=bg)
        self.audio_activity_label.configure(text=text, text_color=fg)

    def update_statuses(self, statuses: Mapping[str, Mapping[str, str]]) -> None:
        """Update all status pills from a mapping of `{key: {"text": ..., "kind": ...}}`."""
        for key, (pill, label, title) in self._pills.items():
            entry = statuses.get(key) or {}
            kind = entry.get("kind", "idle")
            text = entry.get("text", "—")
            bg, fg = get_status_style(kind)
            pill.configure(fg_color=bg)
            label.configure(text=format_pill_text(title, text), text_color=fg)
