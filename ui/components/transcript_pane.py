"""Transcript pane component displaying live interlocutor speech."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING


class TranscriptPane(ctk.CTkFrame):
    """Left workspace card showing the recognized speaker transcript."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "Почуте (Співрозмовник)",
        initial_text: str = "Триває запуск аудіо та локальної моделі Whisper...",
        on_copy: Callable[[str], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["corner_radius"])
        super().__init__(master, **kwargs)

        self._on_copy = on_copy
        self._last_text: str | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["xl"],
            pady=(SPACING["lg"], SPACING["xs"]),
        )
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=title,
            font=FONTS["section_title"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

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

        self.textbox = ctk.CTkTextbox(
            self,
            font=FONTS["transcript"],
            text_color=COLORS["text_transcript"],
            wrap="word",
        )
        self.textbox.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SPACING["lg"],
            pady=(2, SPACING["lg"]),
        )

        if initial_text:
            self.set_text(initial_text)

    def _handle_copy(self) -> None:
        if self._on_copy is not None:
            self._on_copy(self.get_text())

    def get_text(self) -> str:
        """Return the current trimmed transcript text."""
        return self.textbox.get("0.0", "end").strip()

    def set_text(self, text: str) -> bool:
        """Update transcript text only when it differs from the last rendered value."""
        if text == self._last_text:
            return False
        self.textbox.delete("0.0", "end")
        self.textbox.insert("0.0", text)
        self._last_text = text
        return True

    def clear(self, placeholder: str = "Очікую мовлення співрозмовника...") -> None:
        """Reset transcript display to placeholder text."""
        self._last_text = None
        self.set_text(placeholder)
