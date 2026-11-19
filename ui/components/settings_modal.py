"""Settings modal component and pure SettingsData view-model."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable, Mapping, Sequence

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING

STT_MODES: tuple[str, ...] = ("local", "gemini", "openai")
WHISPER_MODELS: tuple[str, ...] = ("tiny", "base", "small", "medium", "large-v3")
GEMINI_MODELS: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
)
LANGUAGES: tuple[str, ...] = ("uk", "en", "auto")


@dataclass
class SettingsData:
    """Typed settings payload exchanged between SettingsModal and app controller."""

    stt_mode: str = "local"
    whisper_model: str = "small"
    gemini_model: str = "gemini-2.5-flash"
    audio_device: str = "default"
    language: str = "uk"
    auto_respond: bool = True
    response_interval: int = 1
    system_prompt: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize settings to a plain dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "SettingsData":
        """Build SettingsData from a dictionary, clamping/validating fields."""
        raw = dict(data or {})
        stt_mode = str(raw.get("stt_mode", "local"))
        if stt_mode not in STT_MODES:
            stt_mode = "local"

        whisper_model = str(raw.get("whisper_model", "small")) or "small"
        gemini_model = str(raw.get("gemini_model", "gemini-2.5-flash")) or "gemini-2.5-flash"
        audio_device = str(raw.get("audio_device", "default")) or "default"
        language = str(raw.get("language", "uk")) or "uk"
        auto_respond = bool(raw.get("auto_respond", True))

        try:
            interval = int(round(float(raw.get("response_interval", 1))))
        except (TypeError, ValueError):
            interval = 1
        interval = max(0, min(5, interval))

        system_prompt = str(raw.get("system_prompt", ""))
        return cls(
            stt_mode=stt_mode,
            whisper_model=whisper_model,
            gemini_model=gemini_model,
            audio_device=audio_device,
            language=language,
            auto_respond=auto_respond,
            response_interval=interval,
            system_prompt=system_prompt,
        )


class SettingsModal(ctk.CTkToplevel):
    """Modal window for configuring STT, LLM, audio device, and prompt settings."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        initial_settings: SettingsData | None = None,
        available_devices: Sequence[str] = ("default",),
        on_save: Callable[[SettingsData], None] | None = None,
        on_cancel: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(master, **kwargs)
        self._on_save = on_save
        self._on_cancel = on_cancel
        settings = initial_settings or SettingsData()
        devices = list(available_devices) or ["default"]
        if settings.audio_device not in devices:
            devices.insert(0, settings.audio_device)

        self.title("Налаштування Ecoute")
        self.geometry("540x560")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._handle_cancel)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        container = ctk.CTkFrame(self, corner_radius=SPACING["corner_radius"])
        container.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=SPACING["xxl"],
            pady=SPACING["xxl"],
        )
        container.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            container,
            text="Налаштування",
            font=FONTS["title"],
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            padx=SPACING["xl"],
            pady=(SPACING["xl"], SPACING["md"]),
        )

        self.stt_mode_var = ctk.StringVar(value=settings.stt_mode)
        self.whisper_model_var = ctk.StringVar(value=settings.whisper_model)
        self.gemini_model_var = ctk.StringVar(value=settings.gemini_model)
        self.device_var = ctk.StringVar(value=settings.audio_device)
        self.language_var = ctk.StringVar(value=settings.language)
        self.auto_respond_var = ctk.BooleanVar(value=settings.auto_respond)
        self.interval_var = ctk.IntVar(value=settings.response_interval)

        self._add_option_row(container, 1, "Режим STT:", self.stt_mode_var, list(STT_MODES))
        self._add_option_row(
            container, 2, "Модель Whisper:", self.whisper_model_var, list(WHISPER_MODELS)
        )
        self._add_option_row(
            container, 3, "Модель Gemini:", self.gemini_model_var, list(GEMINI_MODELS)
        )
        self._add_option_row(container, 4, "Аудіопристрій:", self.device_var, devices)
        self._add_option_row(container, 5, "Мова:", self.language_var, list(LANGUAGES))

        ctk.CTkCheckBox(
            container,
            text="Автоматична відповідь",
            variable=self.auto_respond_var,
            font=FONTS["body"],
        ).grid(
            row=6,
            column=0,
            columnspan=2,
            sticky="w",
            padx=SPACING["xl"],
            pady=SPACING["sm"],
        )

        ctk.CTkLabel(
            container,
            text="Системний промпт:",
            font=FONTS["label_bold"],
        ).grid(
            row=7,
            column=0,
            columnspan=2,
            sticky="w",
            padx=SPACING["xl"],
            pady=(SPACING["md"], SPACING["xs"]),
        )

        self.prompt_textbox = ctk.CTkTextbox(
            container,
            height=130,
            font=FONTS["body"],
            wrap="word",
        )
        self.prompt_textbox.grid(
            row=8,
            column=0,
            columnspan=2,
            sticky="nsew",
            padx=SPACING["xl"],
            pady=(0, SPACING["lg"]),
        )
        if settings.system_prompt:
            self.prompt_textbox.insert("0.0", settings.system_prompt)

        actions = ctk.CTkFrame(container, fg_color=COLORS["bg_transparent"])
        actions.grid(
            row=9,
            column=0,
            columnspan=2,
            sticky="e",
            padx=SPACING["xl"],
            pady=(0, SPACING["xl"]),
        )

        ctk.CTkButton(
            actions,
            text="Скасувати",
            width=110,
            fg_color=COLORS["btn_neutral"],
            hover_color=COLORS["btn_neutral_hover"],
            command=self._handle_cancel,
        ).pack(side="left", padx=(0, SPACING["md"]))

        ctk.CTkButton(
            actions,
            text="Зберегти",
            width=120,
            command=self._handle_save,
        ).pack(side="left")

    def _add_option_row(
        self,
        parent: ctk.CTkFrame,
        row: int,
        label_text: str,
        variable: ctk.StringVar,
        values: list[str],
    ) -> None:
        ctk.CTkLabel(
            parent,
            text=label_text,
            font=FONTS["label_bold"],
        ).grid(
            row=row,
            column=0,
            sticky="w",
            padx=(SPACING["xl"], SPACING["md"]),
            pady=SPACING["xs"],
        )
        ctk.CTkOptionMenu(
            parent,
            variable=variable,
            values=values,
        ).grid(
            row=row,
            column=1,
            sticky="ew",
            padx=(0, SPACING["xl"]),
            pady=SPACING["xs"],
        )

    def collect_settings(self) -> SettingsData:
        """Read current form widget values into a validated SettingsData instance."""
        return SettingsData.from_dict(
            {
                "stt_mode": self.stt_mode_var.get(),
                "whisper_model": self.whisper_model_var.get(),
                "gemini_model": self.gemini_model_var.get(),
                "audio_device": self.device_var.get(),
                "language": self.language_var.get(),
                "auto_respond": self.auto_respond_var.get(),
                "response_interval": self.interval_var.get(),
                "system_prompt": self.prompt_textbox.get("0.0", "end").strip(),
            }
        )

    def _handle_save(self) -> None:
        data = self.collect_settings()
        if self._on_save is not None:
            self._on_save(data)
        self.destroy()

    def _handle_cancel(self) -> None:
        if self._on_cancel is not None:
            self._on_cancel()
        self.destroy()
