"""Collapsible real-time log drawer component."""

from __future__ import annotations

from typing import Callable, Sequence, Tuple

import customtkinter as ctk

from ui.theme import COLORS, FONTS, LOG_TAG_COLORS, SPACING, clamp_widget_scale, scale_font

LogEntry = Tuple[int, str, str]


class LogDrawer(ctk.CTkFrame):
    """Bottom collapsible drawer rendering structured process logs with level tags."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_copy_logs: Callable[[], None] | None = None,
        on_clear_logs: Callable[[], None] | None = None,
        auto_scroll: bool = True,
        initially_visible: bool = False,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["corner_radius"])
        super().__init__(master, **kwargs)

        self._visible = initially_visible
        self._total_count = 0
        self._error_count = 0
        self._scale = 1.0
        self.auto_scroll_var = ctk.BooleanVar(value=auto_scroll)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["xl"],
            pady=(SPACING["md"], SPACING["xs"]),
        )
        header.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            header,
            text="Логи процесів у реальному часі",
            font=FONTS["label_bold"],
            anchor="w",
        )
        self.title_label.grid(row=0, column=0, sticky="w")

        self.auto_scroll_checkbox = ctk.CTkCheckBox(
            header,
            text="Автопрокрутка",
            variable=self.auto_scroll_var,
            font=FONTS["label"],
        )
        self.auto_scroll_checkbox.grid(row=0, column=1, padx=SPACING["lg"])

        self.copy_button = ctk.CTkButton(
            header,
            text="Копіювати логи",
            width=120,
            height=26,
            font=FONTS["label"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=on_copy_logs,
        )
        self.copy_button.grid(row=0, column=2, padx=SPACING["xs"])

        self.clear_button = ctk.CTkButton(
            header,
            text="Очистити логи",
            width=115,
            height=26,
            font=FONTS["label"],
            fg_color=COLORS["btn_danger"],
            hover_color=COLORS["btn_danger_hover"],
            command=on_clear_logs,
        )
        self.clear_button.grid(row=0, column=3, padx=(SPACING["xs"], 0))

        self.textbox = ctk.CTkTextbox(
            self,
            height=170,
            font=FONTS["mono"],
            text_color=COLORS["text_log"],
            wrap="none",
        )
        self.textbox.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SPACING["lg"],
            pady=(2, SPACING["lg"]),
        )
        for level, color in LOG_TAG_COLORS.items():
            self.textbox.tag_config(level, foreground=color)

        if not self._visible:
            self.grid_remove()

    def recolor(self, _color_map: dict[str, str] | None = None) -> None:
        """Re-apply log level tag colors after a theme switch."""
        for level, color in LOG_TAG_COLORS.items():
            self.textbox.tag_config(level, foreground=color)

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale log drawer typography and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        self.title_label.configure(font=scale_font(FONTS["label_bold"], clamped))
        lbl_font = scale_font(FONTS["label"], clamped)
        self.auto_scroll_checkbox.configure(font=lbl_font)
        self.copy_button.configure(font=lbl_font)
        self.clear_button.configure(font=lbl_font)
        self.textbox.configure(font=scale_font(FONTS["mono"], clamped))
        return clamped

    def set_height(self, height: float) -> int:
        """Resize the log drawer textbox height."""
        textbox_height = max(48, int(round(height)))
        self.textbox.configure(height=textbox_height)
        return textbox_height

    @property
    def is_visible(self) -> bool:
        """Return whether the log drawer is currently expanded."""
        return self._visible

    @property
    def total_count(self) -> int:
        """Return total number of appended log lines."""
        return self._total_count

    @property
    def error_count(self) -> int:
        """Return number of appended ERROR log lines."""
        return self._error_count

    def show(self) -> None:
        """Expand the log drawer and scroll to the latest entry."""
        self._visible = True
        self.grid()
        self.textbox.see("end")

    def hide(self) -> None:
        """Collapse the log drawer."""
        self._visible = False
        self.grid_remove()

    def toggle(self) -> bool:
        """Toggle drawer visibility and return the new state."""
        if self._visible:
            self.hide()
        else:
            self.show()
        return self._visible

    def append_logs(self, entries: Sequence[LogEntry]) -> Tuple[int, int]:
        """Append `(seq, level, line)` entries and return `(total_count, error_count)`."""
        if not entries:
            return (self._total_count, self._error_count)

        self._total_count += len(entries)
        for _, level, line in entries:
            if level == "ERROR":
                self._error_count += 1
            self.textbox.insert("end", f"{line}\n", level)

        if self.auto_scroll_var.get():
            self.textbox.see("end")

        return (self._total_count, self._error_count)

    def clear(self) -> None:
        """Clear displayed log lines and reset counters."""
        self.textbox.delete("0.0", "end")
        self._total_count = 0
        self._error_count = 0
