"""Header bar component displaying app title, subtitle, and process status pills."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping, Sequence

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, get_status_style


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


class HeaderBar(ctk.CTkFrame):
    """Top header with application title and live status indicator pills."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "Ecoute — Помічник співбесіди",
        subtitle: str = "  •  лише потік співрозмовника",
        status_specs: Sequence[StatusSpec] = DEFAULT_STATUS_SPECS,
        on_settings_click: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["corner_radius"])
        super().__init__(master, **kwargs)

        self.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        title_box.grid(row=0, column=0, sticky="w", padx=SPACING["xxl"], pady=SPACING["md"])

        ctk.CTkLabel(
            title_box,
            text=title,
            font=FONTS["title"],
        ).pack(side="left")

        if subtitle:
            ctk.CTkLabel(
                title_box,
                text=subtitle,
                font=FONTS["subtitle"],
                text_color=COLORS["text_muted"],
            ).pack(side="left", padx=(SPACING["sm"], 0))

        right_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        right_box.grid(row=0, column=1, sticky="e", padx=SPACING["xl"], pady=SPACING["md"])

        self._pills: dict[str, tuple[ctk.CTkFrame, ctk.CTkLabel, str]] = {}
        idle_bg, idle_fg = get_status_style("idle")
        for idx, spec in enumerate(status_specs):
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
                column=len(status_specs),
                padx=(SPACING["md"], 0),
            )

    def update_statuses(self, statuses: Mapping[str, Mapping[str, str]]) -> None:
        """Update all status pills from a mapping of `{key: {"text": ..., "kind": ...}}`."""
        for key, (pill, label, title) in self._pills.items():
            entry = statuses.get(key) or {}
            kind = entry.get("kind", "idle")
            text = entry.get("text", "—")
            bg, fg = get_status_style(kind)
            pill.configure(fg_color=bg)
            label.configure(text=format_pill_text(title, text), text_color=fg)
