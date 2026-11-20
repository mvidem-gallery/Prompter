"""Action toolbar component with playback, response, interval, and log controls."""

from __future__ import annotations

from typing import Callable, Tuple

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, scale_font


def format_interval_label(seconds: int) -> str:
    """Format the auto-response delay label."""
    return f"Затримка: {seconds} с"


def format_logs_button_state(
    visible: bool,
    total_count: int,
    error_count: int,
) -> Tuple[str, str, str]:
    """Return `(label_text, fg_color, hover_color)` for the logs toggle button."""
    prefix = "Сховати логи" if visible else "Логи"
    if error_count > 0:
        return (
            f"{prefix} ({total_count} • !{error_count})",
            COLORS["btn_error"],
            COLORS["btn_error_hover"],
        )
    return (
        f"{prefix} ({total_count})",
        COLORS["btn_neutral"],
        COLORS["btn_neutral_hover"],
    )


class ActionToolbar(ctk.CTkFrame):
    """Quick-action toolbar for pause, manual response, copy, clear, delay, and logs."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        auto_respond: bool = True,
        response_interval: int = 1,
        mic_enabled: bool = False,
        on_toggle_pause: Callable[[], None] | None = None,
        on_manual_respond: Callable[[], None] | None = None,
        on_copy_response: Callable[[], None] | None = None,
        on_clear_context: Callable[[], None] | None = None,
        on_auto_toggle: Callable[[bool], None] | None = None,
        on_interval_change: Callable[[int], None] | None = None,
        on_toggle_logs: Callable[[], None] | None = None,
        on_export: Callable[[], None] | None = None,
        on_mic_toggle: Callable[[bool], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._on_auto_toggle = on_auto_toggle
        self._on_interval_change = on_interval_change
        self._on_mic_toggle = on_mic_toggle
        self._scale = 1.0
        self.auto_respond_var = ctk.BooleanVar(value=auto_respond)
        self.mic_enabled_var = ctk.BooleanVar(value=mic_enabled)

        self.grid_columnconfigure(5, weight=1)

        self.pause_button = ctk.CTkButton(
            self,
            text="Пауза",
            width=120,
            state="disabled",
            command=on_toggle_pause,
        )
        self.pause_button.grid(
            row=0, column=0, padx=(SPACING["lg"], SPACING["sm"]), pady=SPACING["md"]
        )
        self._default_pause_fg = self.pause_button.cget("fg_color")

        self.respond_button = ctk.CTkButton(
            self,
            text="Відповісти зараз",
            width=155,
            state="disabled",
            command=on_manual_respond,
        )
        self.respond_button.grid(row=0, column=1, padx=SPACING["sm"], pady=SPACING["md"])

        self.copy_answer_button = ctk.CTkButton(
            self,
            text="Копіювати відповідь",
            width=160,
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=on_copy_response,
        )
        self.copy_answer_button.grid(row=0, column=2, padx=SPACING["sm"], pady=SPACING["md"])

        self.clear_button = ctk.CTkButton(
            self,
            text="Очистити",
            width=105,
            fg_color=COLORS["btn_danger"],
            hover_color=COLORS["btn_danger_hover"],
            command=on_clear_context,
        )
        self.clear_button.grid(row=0, column=3, padx=SPACING["sm"], pady=SPACING["md"])

        self.auto_checkbox = ctk.CTkCheckBox(
            self,
            text="Авто-відповідь",
            variable=self.auto_respond_var,
            command=self._handle_auto_toggle,
        )
        self.auto_checkbox.grid(
            row=0, column=4, padx=(SPACING["xxl"], SPACING["md"]), pady=SPACING["md"]
        )

        interval_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        interval_box.grid(row=0, column=5, sticky="w", padx=SPACING["sm"], pady=SPACING["md"])

        self.interval_label = ctk.CTkLabel(
            interval_box,
            text=format_interval_label(response_interval),
            font=FONTS["label"],
            text_color=COLORS["text_secondary"],
        )
        self.interval_label.pack(side="left", padx=(0, SPACING["md"]))

        self.interval_slider = ctk.CTkSlider(
            interval_box,
            from_=0,
            to=5,
            number_of_steps=5,
            width=120,
            command=self._handle_interval_change,
        )
        self.interval_slider.set(response_interval)
        self.interval_slider.pack(side="left")

        right_col = 6
        self.mic_checkbox: ctk.CTkCheckBox | None = None
        if on_mic_toggle is not None:
            self.mic_checkbox = ctk.CTkCheckBox(
                self,
                text="Мікрофон",
                variable=self.mic_enabled_var,
                command=self._handle_mic_toggle,
            )
            self.mic_checkbox.grid(
                row=0, column=right_col, padx=SPACING["sm"], pady=SPACING["md"], sticky="e"
            )
            right_col += 1

        self.export_button: ctk.CTkButton | None = None
        if on_export is not None:
            self.export_button = ctk.CTkButton(
                self,
                text="Експорт",
                width=95,
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=on_export,
            )
            self.export_button.grid(
                row=0, column=right_col, padx=SPACING["sm"], pady=SPACING["md"], sticky="e"
            )
            right_col += 1

        self.logs_button = ctk.CTkButton(
            self,
            text="Логи (0)",
            width=130,
            fg_color=COLORS["btn_neutral"],
            hover_color=COLORS["btn_neutral_hover"],
            command=on_toggle_logs,
        )
        self.logs_button.grid(
            row=0,
            column=right_col,
            padx=(SPACING["sm"], SPACING["lg"]),
            pady=SPACING["md"],
            sticky="e",
        )

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale toolbar control fonts and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        btn_font = scale_font(FONTS["body"], clamped)
        lbl_font = scale_font(FONTS["label"], clamped)
        for btn in (
            self.pause_button,
            self.respond_button,
            self.copy_answer_button,
            self.clear_button,
            self.logs_button,
            self.export_button,
        ):
            if btn is not None:
                btn.configure(font=btn_font)
        self.auto_checkbox.configure(font=lbl_font)
        self.interval_label.configure(font=lbl_font)
        if self.mic_checkbox is not None:
            self.mic_checkbox.configure(font=lbl_font)
        return clamped

    def _handle_auto_toggle(self) -> None:
        if self._on_auto_toggle is not None:
            self._on_auto_toggle(bool(self.auto_respond_var.get()))

    def _handle_mic_toggle(self) -> None:
        if self._on_mic_toggle is not None:
            self._on_mic_toggle(bool(self.mic_enabled_var.get()))

    def set_mic_enabled(self, enabled: bool) -> None:
        """Programmatically update the microphone toggle state."""
        self.mic_enabled_var.set(bool(enabled))

    def _handle_interval_change(self, value: float) -> None:
        seconds = int(round(value))
        self.interval_label.configure(text=format_interval_label(seconds))
        if self._on_interval_change is not None:
            self._on_interval_change(seconds)

    def set_pipeline_ready(self, ready: bool) -> None:
        """Enable or disable pipeline-dependent buttons."""
        state = "normal" if ready else "disabled"
        self.pause_button.configure(state=state)
        self.respond_button.configure(state=state)

    def set_paused(self, paused: bool) -> None:
        """Update pause button appearance to reflect paused/running state."""
        self.pause_button.configure(
            text="Продовжити" if paused else "Пауза",
            fg_color=COLORS["btn_paused"] if paused else self._default_pause_fg,
        )

    def set_interval(self, seconds: int) -> None:
        """Programmatically set the delay slider and label."""
        clamped = max(0, min(5, int(seconds)))
        self.interval_slider.set(clamped)
        self.interval_label.configure(text=format_interval_label(clamped))

    def set_copy_feedback(self, copied: bool) -> None:
        """Toggle temporary confirmation text on the copy-response button."""
        self.copy_answer_button.configure(
            text="Скопійовано ✓" if copied else "Копіювати відповідь"
        )

    def update_logs_button(
        self,
        visible: bool,
        total_count: int,
        error_count: int,
    ) -> None:
        """Update the logs toggle button label and error highlight."""
        text, fg_color, hover_color = format_logs_button_state(
            visible=visible,
            total_count=total_count,
            error_count=error_count,
        )
        self.logs_button.configure(
            text=text,
            fg_color=fg_color,
            hover_color=hover_color,
        )
