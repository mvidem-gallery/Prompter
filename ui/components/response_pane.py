"""Response pane component displaying AI-generated interview suggestions."""

from __future__ import annotations

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING


class ResponsePane(ctk.CTkFrame):
    """Right workspace card showing the streaming Gemini suggestion and status."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str = "Підказка Gemini",
        initial_status: str = "Ініціалізація...",
        initial_text: str = (
            "Очікую на завершення ініціалізації та першу фразу співрозмовника..."
        ),
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["corner_radius"])
        super().__init__(master, **kwargs)

        self._last_text: str | None = None
        self._last_status: str | None = None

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

        self.status_label = ctk.CTkLabel(
            header,
            text=initial_status,
            font=FONTS["label"],
            text_color=COLORS["text_muted"],
            anchor="e",
        )
        self.status_label.grid(row=0, column=1, sticky="e")
        self._last_status = initial_status

        self.textbox = ctk.CTkTextbox(
            self,
            font=FONTS["response"],
            text_color=COLORS["text_response"],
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

    def get_text(self) -> str:
        """Return the current trimmed response text."""
        return self.textbox.get("0.0", "end").strip()

    def set_text(self, text: str) -> bool:
        """Update response text only when it differs from the last rendered value."""
        if text == self._last_text:
            return False
        self.textbox.delete("0.0", "end")
        self.textbox.insert("0.0", text)
        self._last_text = text
        return True

    def set_status(self, status_text: str) -> bool:
        """Update the Gemini detail status label when changed."""
        if status_text == self._last_status:
            return False
        self.status_label.configure(text=status_text)
        self._last_status = status_text
        return True

    def clear(
        self,
        placeholder: str = "Очікую на репліку співрозмовника для підказки...",
    ) -> None:
        """Reset response display to placeholder text."""
        self._last_text = None
        self.set_text(placeholder)
