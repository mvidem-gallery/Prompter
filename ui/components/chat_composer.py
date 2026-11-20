"""Gemini-style chat composer with quick-action chips, context toggle, and send/stop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence, Tuple

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, scale_font


@dataclass(frozen=True)
class QuickActionChip:
    """Definition of a quick-action prompt chip above the chat input."""

    key: str
    label: str
    prompt: str


DEFAULT_QUICK_ACTIONS: tuple[QuickActionChip, ...] = (
    QuickActionChip(
        key="explain",
        label="Explain",
        prompt="Поясни це просто та структуровано.",
    ),
    QuickActionChip(
        key="formula",
        label="Formula",
        prompt="Запиши ключові формули у форматі LaTeX та поясни змінні.",
    ),
    QuickActionChip(
        key="code",
        label="Code",
        prompt="Наведи чистий приклад коду та коротко поясни його.",
    ),
    QuickActionChip(
        key="summarize",
        label="Summarize",
        prompt="Підсумуй головні тези коротко й по суті.",
    ),
)


def format_composer_button_state(is_streaming: bool) -> Tuple[str, str, str, str]:
    """Return `(text, fg_color, hover_color, text_color)` for the Send/Stop button."""
    if is_streaming:
        return (
            "Зупинити",
            COLORS["btn_danger"],
            COLORS["btn_danger_hover"],
            COLORS["accent_recording"],
        )
    return (
        "Надіслати",
        COLORS["accent_gemini"],
        COLORS["accent_gemini_hover"],
        COLORS["bg_app"],
    )


class ChatComposer(ctk.CTkFrame):
    """Gemini-style rounded input bar with quick-action chips and context toggle."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        placeholder: str = "Запитайте Gemini... (Enter — надіслати, Shift+Enter — новий рядок)",
        use_transcript_context: bool = True,
        quick_actions: Sequence[QuickActionChip] = DEFAULT_QUICK_ACTIONS,
        on_send: Callable[[str], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_quick_action: Callable[[QuickActionChip], None] | None = None,
        on_context_toggle: Callable[[bool], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._placeholder = placeholder
        self._on_send = on_send
        self._on_stop = on_stop
        self._on_quick_action = on_quick_action
        self._on_context_toggle = on_context_toggle
        self._is_streaming = False
        self._scale = 1.0

        self.use_context_var = ctk.BooleanVar(value=use_transcript_context)
        self.chip_buttons: dict[str, ctk.CTkButton] = {}

        self.grid_columnconfigure(0, weight=1)

        top_bar = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        top_bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["card_pad"],
            pady=(SPACING["md"], SPACING["xs"]),
        )
        top_bar.grid_columnconfigure(0, weight=1)

        chips_frame = ctk.CTkFrame(top_bar, fg_color=COLORS["bg_transparent"])
        chips_frame.grid(row=0, column=0, sticky="w")

        for idx, chip in enumerate(quick_actions):
            btn = ctk.CTkButton(
                chips_frame,
                text=chip.label,
                width=82,
                height=26,
                corner_radius=SPACING["chip_radius"],
                font=FONTS["chip"],
                fg_color=COLORS["bg_elevated"],
                hover_color=COLORS["btn_secondary_hover"],
                text_color=COLORS["text_secondary"],
                border_width=1,
                border_color=COLORS["border_subtle"],
                command=lambda c=chip: self._handle_quick_action(c),
            )
            btn.grid(row=0, column=idx, padx=(0, SPACING["sm"]))
            self.chip_buttons[chip.key] = btn

        switch_cls = getattr(ctk, "CTkSwitch", ctk.CTkCheckBox)
        self.context_toggle = switch_cls(
            top_bar,
            text="Use transcript context",
            variable=self.use_context_var,
            font=FONTS["label"],
            text_color=COLORS["text_secondary"],
            progress_color=COLORS["accent_gemini"],
            command=self._handle_context_toggle,
        )
        self.context_toggle.grid(row=0, column=1, sticky="e", padx=(SPACING["md"], 0))

        input_shell = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_input"],
            corner_radius=SPACING["composer_radius"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        input_shell.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=SPACING["card_pad"],
            pady=(SPACING["xs"], SPACING["md"]),
        )
        input_shell.grid_columnconfigure(0, weight=1)

        self.textbox = ctk.CTkTextbox(
            input_shell,
            height=64,
            font=FONTS["chat_input"],
            fg_color=COLORS["bg_transparent"],
            text_color=COLORS["text_primary"],
            wrap="word",
        )
        self.textbox.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=(SPACING["xl"], SPACING["sm"]),
            pady=SPACING["sm"],
        )
        if hasattr(self.textbox, "bind"):
            self.textbox.bind("<Return>", self.handle_return_key)
            self.textbox.bind("<Shift-Return>", self.handle_shift_return_key)

        btn_text, btn_fg, btn_hover, btn_tc = format_composer_button_state(False)
        self.action_button = ctk.CTkButton(
            input_shell,
            text=btn_text,
            width=108,
            height=36,
            corner_radius=SPACING["bubble_radius"],
            font=FONTS["label_bold"],
            fg_color=btn_fg,
            hover_color=btn_hover,
            text_color=btn_tc,
            command=self._handle_action_button,
        )
        self.action_button.grid(
            row=0,
            column=1,
            sticky="se",
            padx=(SPACING["xs"], SPACING["md"]),
            pady=SPACING["md"],
        )

    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    def set_scale(self, scale: float) -> float:
        """Scale composer typography and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        chip_font = scale_font(FONTS["chip"], clamped)
        for btn in self.chip_buttons.values():
            btn.configure(font=chip_font)
        self.context_toggle.configure(font=scale_font(FONTS["label"], clamped))
        self.textbox.configure(font=scale_font(FONTS["chat_input"], clamped))
        self.action_button.configure(font=scale_font(FONTS["label_bold"], clamped))
        return clamped

    def set_height(self, height: float) -> int:
        """Resize the composer input textbox to match a target overall composer height."""
        textbox_height = max(36, int(round(height)) - 56)
        self.textbox.configure(height=textbox_height)
        return textbox_height

    def handle_return_key(self, _event: object = None) -> str:
        """Send message on Enter (unless streaming) and suppress newline insertion."""
        if not self._is_streaming:
            self.submit()
        return "break"

    def handle_shift_return_key(self, _event: object = None) -> None:
        """Allow Shift+Enter to insert a newline."""
        return None

    def _handle_action_button(self) -> None:
        if self._is_streaming:
            if self._on_stop is not None:
                self._on_stop()
            return
        self.submit()

    def _handle_quick_action(self, chip: QuickActionChip) -> None:
        if self._on_quick_action is not None:
            self._on_quick_action(chip)
            return
        if self._on_send is not None and not self._is_streaming:
            self._on_send(chip.prompt)

    def _handle_context_toggle(self) -> None:
        if self._on_context_toggle is not None:
            self._on_context_toggle(self.is_context_enabled())

    def get_text(self) -> str:
        """Return the trimmed text currently in the composer input."""
        return self.textbox.get("0.0", "end").strip()

    def set_text(self, text: str) -> None:
        """Replace the composer input text."""
        self.textbox.delete("0.0", "end")
        if text:
            self.textbox.insert("0.0", text)

    def clear(self) -> None:
        """Clear the composer input."""
        self.set_text("")

    def submit(self) -> bool:
        """Send the current input text if non-empty and clear the input box."""
        if self._is_streaming:
            return False
        text = self.get_text()
        if not text:
            return False
        self.clear()
        if self._on_send is not None:
            self._on_send(text)
        return True

    def set_streaming(self, streaming: bool) -> None:
        """Toggle between Send (idle) and Stop (streaming) button states."""
        self._is_streaming = bool(streaming)
        text, fg, hover, tc = format_composer_button_state(self._is_streaming)
        self.action_button.configure(
            text=text,
            fg_color=fg,
            hover_color=hover,
            text_color=tc,
        )

    def is_streaming(self) -> bool:
        """Return True if the composer is currently in streaming/Stop mode."""
        return self._is_streaming

    def is_context_enabled(self) -> bool:
        """Return True when 'Use transcript context' is enabled."""
        return bool(self.use_context_var.get())

    def set_context_enabled(self, enabled: bool) -> None:
        """Programmatically update the 'Use transcript context' switch."""
        self.use_context_var.set(bool(enabled))
