"""Per-widget UI scaling popover component."""

from __future__ import annotations

from typing import Callable, Mapping

import customtkinter as ctk

from ui.theme import (
    COLORS,
    DEFAULT_WIDGET_SCALES,
    FONTS,
    SPACING,
    WIDGET_SCALE_MAX,
    WIDGET_SCALE_MIN,
    clamp_widget_scale,
)

SCALE_STEP = 0.05

WIDGET_SCALE_LABELS: tuple[tuple[str, str], ...] = (
    ("header", "Заголовок"),
    ("toolbar", "Панель дій"),
    ("transcript", "Транскрипт"),
    ("chat", "Чат Gemini"),
    ("composer", "Поле вводу"),
    ("logs", "Логи"),
)


def format_scale_percent(scale: float) -> str:
    """Format a widget scale factor as an integer percentage string."""
    return f"{int(round(clamp_widget_scale(scale) * 100))}%"


class WidgetScalePopover(ctk.CTkToplevel):
    """Floating popover with independent scale sliders and steppers per widget."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        initial_scales: Mapping[str, float] | None = None,
        on_scale_change: Callable[[str, float], None] | None = None,
        on_reset: Callable[[dict[str, float]], None] | None = None,
        on_close: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(master, **kwargs)
        self._on_scale_change = on_scale_change
        self._on_reset = on_reset
        self._on_close = on_close

        self._scales: dict[str, float] = {
            key: clamp_widget_scale((initial_scales or {}).get(key, DEFAULT_WIDGET_SCALES[key]))
            for key, _ in WIDGET_SCALE_LABELS
        }
        self._sliders: dict[str, ctk.CTkSlider] = {}
        self._percent_labels: dict[str, ctk.CTkLabel] = {}
        self._minus_buttons: dict[str, ctk.CTkButton] = {}
        self._plus_buttons: dict[str, ctk.CTkButton] = {}

        self.title("Масштаб віджетів")
        self.geometry("460x360")
        self.resizable(False, False)
        if master is not None:
            self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._handle_close)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        container = ctk.CTkFrame(
            self,
            corner_radius=SPACING["card_radius"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        container.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=SPACING["lg"],
            pady=SPACING["lg"],
        )
        container.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(
            container,
            text="Масштаб віджетів (75% – 160%)",
            font=FONTS["section_title"],
            text_color=COLORS["text_primary"],
            anchor="w",
        ).grid(
            row=0,
            column=0,
            columnspan=5,
            sticky="w",
            padx=SPACING["xl"],
            pady=(SPACING["lg"], SPACING["md"]),
        )

        steps = int(round((WIDGET_SCALE_MAX - WIDGET_SCALE_MIN) / SCALE_STEP))
        for idx, (key, label_text) in enumerate(WIDGET_SCALE_LABELS, start=1):
            current = self._scales[key]

            ctk.CTkLabel(
                container,
                text=label_text,
                font=FONTS["label_bold"],
                text_color=COLORS["text_primary"],
                anchor="w",
            ).grid(
                row=idx,
                column=0,
                sticky="w",
                padx=(SPACING["xl"], SPACING["md"]),
                pady=SPACING["xs"],
            )

            minus_btn = ctk.CTkButton(
                container,
                text="−",
                width=28,
                height=26,
                font=FONTS["label_bold"],
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=lambda k=key: self.step_widget_scale(k, -SCALE_STEP),
            )
            minus_btn.grid(row=idx, column=1, padx=(0, SPACING["xs"]), pady=SPACING["xs"])
            self._minus_buttons[key] = minus_btn

            slider = ctk.CTkSlider(
                container,
                from_=WIDGET_SCALE_MIN,
                to=WIDGET_SCALE_MAX,
                number_of_steps=steps,
                width=160,
                command=lambda val, k=key: self._handle_slider(k, val),
            )
            slider.set(current)
            slider.grid(row=idx, column=2, sticky="ew", padx=SPACING["xs"], pady=SPACING["xs"])
            self._sliders[key] = slider

            plus_btn = ctk.CTkButton(
                container,
                text="+",
                width=28,
                height=26,
                font=FONTS["label_bold"],
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                command=lambda k=key: self.step_widget_scale(k, SCALE_STEP),
            )
            plus_btn.grid(row=idx, column=3, padx=(SPACING["xs"], SPACING["sm"]), pady=SPACING["xs"])
            self._plus_buttons[key] = plus_btn

            pct_label = ctk.CTkLabel(
                container,
                text=format_scale_percent(current),
                font=FONTS["label"],
                text_color=COLORS["text_secondary"],
                width=46,
                anchor="e",
            )
            pct_label.grid(
                row=idx,
                column=4,
                sticky="e",
                padx=(0, SPACING["xl"]),
                pady=SPACING["xs"],
            )
            self._percent_labels[key] = pct_label

        actions = ctk.CTkFrame(container, fg_color=COLORS["bg_transparent"])
        actions.grid(
            row=len(WIDGET_SCALE_LABELS) + 1,
            column=0,
            columnspan=5,
            sticky="ew",
            padx=SPACING["xl"],
            pady=(SPACING["lg"], SPACING["lg"]),
        )
        actions.grid_columnconfigure(0, weight=1)

        self.reset_button = ctk.CTkButton(
            actions,
            text="Reset 100%",
            width=116,
            height=30,
            font=FONTS["label_bold"],
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            command=self.reset_all,
        )
        self.reset_button.grid(row=0, column=0, sticky="w")

        self.close_button = ctk.CTkButton(
            actions,
            text="Закрити",
            width=96,
            height=30,
            font=FONTS["label"],
            fg_color=COLORS["btn_neutral"],
            hover_color=COLORS["btn_neutral_hover"],
            command=self._handle_close,
        )
        self.close_button.grid(row=0, column=1, sticky="e")

    def _handle_slider(self, key: str, value: float) -> None:
        self.set_widget_scale(key, value, notify=True)

    def _handle_close(self) -> None:
        if self._on_close is not None:
            self._on_close()
        self.destroy()

    def get_scales(self) -> dict[str, float]:
        """Return a copy of the current per-widget scale mapping."""
        return dict(self._scales)

    def set_widget_scale(self, key: str, scale: float, *, notify: bool = True) -> float:
        """Set and clamp the scale for a specific widget, updating slider and label."""
        if key not in self._scales:
            raise KeyError(f"Unknown widget scale key: {key}")
        clamped = round(clamp_widget_scale(scale), 2)
        self._scales[key] = clamped
        self._sliders[key].set(clamped)
        self._percent_labels[key].configure(text=format_scale_percent(clamped))
        if notify and self._on_scale_change is not None:
            self._on_scale_change(key, clamped)
        return clamped

    def step_widget_scale(self, key: str, delta: float) -> float:
        """Increment or decrement a widget's scale by delta and notify listeners."""
        if key not in self._scales:
            raise KeyError(f"Unknown widget scale key: {key}")
        return self.set_widget_scale(key, self._scales[key] + delta, notify=True)

    def reset_all(self) -> dict[str, float]:
        """Reset all widget scales to 1.0 (100%) and notify listeners."""
        for key, _ in WIDGET_SCALE_LABELS:
            self.set_widget_scale(key, 1.0, notify=True)
        scales = self.get_scales()
        if self._on_reset is not None:
            self._on_reset(scales)
        return scales
