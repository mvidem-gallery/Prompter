"""Transcript pane component displaying live interlocutor speech with search/filter."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, scale_font


def filter_transcript_lines(text: str, query: str) -> str:
    """Filter transcript lines case-insensitively by query string."""
    needle = (query or "").strip().lower()
    if not needle:
        return text
    matched = [line for line in text.splitlines() if needle in line.lower()]
    return "\n".join(matched)


class TranscriptPane(ctk.CTkFrame):
    """Left workspace card showing the recognized speaker transcript and search bar."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "Почуте (Співрозмовник)",
        initial_text: str = "Триває запуск аудіо та локальної моделі Whisper...",
        on_copy: Callable[[str], None] | None = None,
        on_filter_change: Callable[[str], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._on_copy = on_copy
        self._on_filter_change = on_filter_change
        self._last_text: str | None = None
        self._full_text: str = ""
        self._filter_query: str = ""
        self._scale = 1.0
        self.search_var = ctk.StringVar(value="")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["xl"],
            pady=(SPACING["lg"], SPACING["xs"]),
        )
        header.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            header,
            text=title,
            font=FONTS["section_title"],
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.title_label.grid(row=0, column=0, sticky="w")

        self.copy_button = ctk.CTkButton(
            header,
            text="Копіювати",
            width=86,
            height=26,
            font=FONTS["label"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=self._handle_copy,
        )
        self.copy_button.grid(row=0, column=1, sticky="e")

        entry_cls = getattr(ctk, "CTkEntry", None)
        self.search_entry: ctk.CTkEntry | None = None
        self.clear_filter_button: ctk.CTkButton | None = None
        if entry_cls is not None:
            search_row = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
            search_row.grid(
                row=1,
                column=0,
                sticky="ew",
                padx=SPACING["lg"],
                pady=(0, SPACING["xs"]),
            )
            search_row.grid_columnconfigure(0, weight=1)

            self.search_entry = entry_cls(
                search_row,
                textvariable=self.search_var,
                placeholder_text="Пошук у транскрипті...",
                height=30,
                font=FONTS["body"],
                fg_color=COLORS["bg_app"],
                border_color=COLORS["border_subtle"],
                text_color=COLORS["text_primary"],
            )
            self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, SPACING["xs"]))
            if hasattr(self.search_entry, "bind"):
                self.search_entry.bind("<KeyRelease>", self._handle_search_key)

            self.clear_filter_button = ctk.CTkButton(
                search_row,
                text="✕",
                width=30,
                height=30,
                font=FONTS["label"],
                fg_color=COLORS["btn_neutral"],
                hover_color=COLORS["btn_neutral_hover"],
                command=self.clear_filter,
            )
            self.clear_filter_button.grid(row=0, column=1, sticky="e")

        self.textbox = ctk.CTkTextbox(
            self,
            font=FONTS["transcript"],
            fg_color=COLORS["bg_app"],
            text_color=COLORS["text_transcript"],
            wrap="word",
        )
        self.textbox.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=SPACING["lg"],
            pady=(2, SPACING["lg"]),
        )

        if initial_text:
            self.set_text(initial_text)

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale transcript pane typography and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        self.title_label.configure(font=scale_font(FONTS["section_title"], clamped))
        self.copy_button.configure(font=scale_font(FONTS["label"], clamped))
        if self.search_entry is not None:
            self.search_entry.configure(font=scale_font(FONTS["body"], clamped))
        if self.clear_filter_button is not None:
            self.clear_filter_button.configure(font=scale_font(FONTS["label"], clamped))
        self.textbox.configure(font=scale_font(FONTS["transcript"], clamped))
        return clamped

    def _handle_copy(self) -> None:
        if self._on_copy is not None:
            self._on_copy(self.get_text())

    def _handle_search_key(self, _event: object = None) -> None:
        self.set_filter(self.search_var.get())

    def _render_displayed_text(self) -> None:
        displayed = filter_transcript_lines(self._full_text, self._filter_query)
        self.textbox.delete("0.0", "end")
        if displayed:
            self.textbox.insert("0.0", displayed)
        elif self._filter_query.strip():
            self.textbox.insert("0.0", "Нічого не знайдено за фільтром.")

    def get_text(self) -> str:
        """Return the current trimmed full transcript text."""
        if self._full_text:
            return self._full_text.strip()
        return self.textbox.get("0.0", "end").strip()

    def get_filtered_text(self) -> str:
        """Return the currently displayed (filtered) transcript text."""
        return self.textbox.get("0.0", "end").strip()

    def set_filter(self, query: str) -> str:
        """Apply a search filter to the transcript view and return filtered text."""
        self._filter_query = query or ""
        if self.search_var.get() != self._filter_query:
            self.search_var.set(self._filter_query)
        self._render_displayed_text()
        if self._on_filter_change is not None:
            self._on_filter_change(self._filter_query)
        return self.get_filtered_text()

    def clear_filter(self) -> None:
        """Clear the active search filter and show the full transcript."""
        self.set_filter("")

    def set_text(self, text: str) -> bool:
        """Update transcript text only when it differs from the last rendered value."""
        if text == self._last_text:
            return False
        self._full_text = text
        self._last_text = text
        self._render_displayed_text()
        return True

    def clear(self, placeholder: str = "Очікую мовлення співрозмовника...") -> None:
        """Reset transcript display to placeholder text."""
        self._last_text = None
        self._full_text = ""
        self.set_text(placeholder)
