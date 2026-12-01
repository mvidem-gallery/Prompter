"""Command bar: REC timer, Live/Mic toggles, profile, STT and AI controls, theme toggle and settings.

Mirrors the React `CommandBar` (src/frontend/src/components/CommandBar.tsx). Every selector is an inline
`CTkOptionMenu`, so the current value is always visible and changing it takes one click.
"""

from __future__ import annotations

from typing import Callable, Sequence

import customtkinter as ctk

from ui.theme import COLORS, FONTS, SPACING, clamp_widget_scale, scale_font

STT_MACHINES: tuple[tuple[str, str], ...] = (
    ("local", "Local"),
    ("remote", "Remote"),
    ("gemini", "Gemini"),
    ("openai", "OpenAI"),
)
LOCAL_WHISPER_SIZES: tuple[str, ...] = (
    "tiny",
    "base",
    "small",
    "medium",
    "large-v3",
    "large-v3-turbo",
)
REMOTE_WHISPER_MODEL_PRESETS: tuple[str, ...] = (
    "large-v3-turbo",
    "large-v3",
    "distil-large-v3",
    "medium",
    "small",
)
OPENAI_STT_MODEL = "whisper-1"
AI_PROVIDERS: tuple[tuple[str, str], ...] = (("gemini", "Gemini"), ("claude", "Claude"))
MANAGE_PROFILES_LABEL = "Керувати…"
RESTART_LABEL = "Застосувати й перезапустити запис"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_CLAUDE_MODEL = "claude-sonnet-4-5"


def format_elapsed(total_seconds: float) -> str:
    """Format elapsed recording time as mm:ss (h:mm:ss from one hour), like the React timer."""
    s = max(0, int(total_seconds))
    mm, ss = divmod(s, 60)
    if s >= 3600:
        return f"{mm // 60}:{mm % 60:02d}:{ss:02d}"
    return f"{mm:02d}:{ss:02d}"


def stt_machine_label(mode: str) -> str:
    """Return the display label for an STT machine id."""
    for machine_id, label in STT_MACHINES:
        if machine_id == mode:
            return label
    return mode or "Local"


def stt_machine_id(label: str) -> str:
    """Return the STT machine id for a display label (unknown labels fall back to 'local')."""
    for machine_id, machine_label in STT_MACHINES:
        if label in (machine_id, machine_label):
            return machine_id
    return "local"


def stt_models_for(mode: str, current: str = "", transcriber_models: Sequence[str] = ()) -> list[str]:
    """Return the model choices for an STT machine, always including the current model."""
    if mode == "remote":
        options = list(REMOTE_WHISPER_MODEL_PRESETS)
    elif mode == "gemini":
        options = list(transcriber_models)
    elif mode == "openai":
        options = [OPENAI_STT_MODEL]
    else:
        options = list(LOCAL_WHISPER_SIZES)
    if current and current not in options:
        options.insert(0, current)
    return options


def stt_signature(mode: str, model: str) -> str:
    """Identity of the STT setup a recording was started with."""
    return f"{mode}|{model}"


def ai_models_for(
    provider: str,
    current: str = "",
    gemini_models: Sequence[str] = (),
    claude_models: Sequence[str] = (),
) -> list[str]:
    """Return the model choices for an AI provider (current model included only if it belongs)."""
    options = list(claude_models if provider == "claude" else gemini_models)
    if current and current not in options and _belongs_to(provider, current):
        options.insert(0, current)
    return list(dict.fromkeys(options))


def _belongs_to(provider: str, model: str) -> bool:
    return model.startswith("claude") if provider == "claude" else not model.startswith("claude")


def resolve_ai_model(
    provider: str,
    current: str,
    gemini_models: Sequence[str],
    claude_models: Sequence[str],
) -> str:
    """Keep the active model if it belongs to the provider, else use the provider's first model."""
    options = ai_models_for(provider, "", gemini_models, claude_models)
    if current and current in options:
        return current
    if options:
        return options[0]
    return DEFAULT_CLAUDE_MODEL if provider == "claude" else DEFAULT_GEMINI_MODEL


def format_rec_button(recording: bool, elapsed_seconds: float = 0.0) -> str:
    """Label of the REC button: idle shows `● REC`, recording shows `■ REC mm:ss`."""
    if recording:
        return f"■ REC {format_elapsed(elapsed_seconds)}"
    return "● REC"


def format_toggle_label(title: str, enabled: bool) -> str:
    """Label of an on/off chip, e.g. `Live ◉` / `Mic ○`."""
    return f"{title} {'◉' if enabled else '○'}"


class CommandBar(ctk.CTkFrame):
    """Top bar: `● REC mm:ss | Live ◉ | Mic ◉ || Profile ▾ | STT … | AI … | theme | ⚙`."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        *,
        recording: bool = False,
        live: bool = False,
        mic_enabled: bool = False,
        profiles: Sequence[tuple[str, str]] = (),
        active_profile_id: str = "",
        stt_mode: str = "local",
        stt_model: str = "base",
        transcriber_models: Sequence[str] = (),
        provider: str = "gemini",
        ai_model: str = DEFAULT_GEMINI_MODEL,
        gemini_models: Sequence[str] = (),
        claude_models: Sequence[str] = (),
        theme: str = "dark",
        on_toggle_recording: Callable[[], None] | None = None,
        on_toggle_live: Callable[[bool], None] | None = None,
        on_toggle_mic: Callable[[bool], None] | None = None,
        on_select_profile: Callable[[str], None] | None = None,
        on_manage_profiles: Callable[[], None] | None = None,
        on_stt_change: Callable[[str, str | None], None] | None = None,
        on_ai_change: Callable[[str, str | None], None] | None = None,
        on_restart_recording: Callable[[], None] | None = None,
        on_toggle_theme: Callable[[], None] | None = None,
        on_open_settings: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("corner_radius", SPACING["card_radius"])
        kwargs.setdefault("fg_color", COLORS["bg_surface"])
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", COLORS["border_subtle"])
        super().__init__(master, **kwargs)

        self._scale = 1.0
        self._recording = bool(recording)
        self._elapsed_text = format_elapsed(0)
        self._live = bool(live)
        self._mic = bool(mic_enabled)
        self._profiles: list[tuple[str, str]] = list(profiles)
        self._active_profile_id = active_profile_id
        self._stt_mode = stt_mode
        self._stt_model = stt_model
        self._transcriber_models = tuple(transcriber_models)
        self._provider = provider
        self._ai_model = ai_model
        self._gemini_models = tuple(gemini_models)
        self._claude_models = tuple(claude_models)
        self._theme = theme
        self._restart_needed = False

        self._on_toggle_recording = on_toggle_recording
        self._on_toggle_live = on_toggle_live
        self._on_toggle_mic = on_toggle_mic
        self._on_select_profile = on_select_profile
        self._on_manage_profiles = on_manage_profiles
        self._on_stt_change = on_stt_change
        self._on_ai_change = on_ai_change
        self._on_restart_recording = on_restart_recording
        self._on_toggle_theme = on_toggle_theme
        self._on_open_settings = on_open_settings

        pad_y = SPACING["md"]
        gap = SPACING["xs"]
        self.grid_columnconfigure(8, weight=1)

        # --- REC + toggles ---
        self.rec_button = ctk.CTkButton(
            self,
            text=format_rec_button(self._recording),
            width=118,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            state="disabled",
            command=self._handle_rec,
        )
        self.rec_button.grid(row=0, column=0, padx=(SPACING["lg"], gap), pady=pad_y)

        self.live_button = ctk.CTkButton(
            self,
            text=format_toggle_label("Live", self._live),
            width=74,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            command=self._handle_live,
        )
        self.live_button.grid(row=0, column=1, padx=gap, pady=pad_y)

        self.mic_button = ctk.CTkButton(
            self,
            text=format_toggle_label("Mic", self._mic),
            width=74,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            command=self._handle_mic,
        )
        self.mic_button.grid(row=0, column=2, padx=gap, pady=pad_y)

        # --- Profile ---
        self.profile_var = ctk.StringVar(value=self._profile_name(active_profile_id))
        self.profile_menu = ctk.CTkOptionMenu(
            self,
            values=self._profile_values(),
            variable=self.profile_var,
            width=128,
            height=30,
            font=FONTS["label"],
            dynamic_resizing=False,
            command=self._handle_profile,
        )
        self.profile_menu.grid(row=0, column=3, padx=(SPACING["xl"], gap), pady=pad_y)

        # --- STT ---
        self.stt_label = ctk.CTkLabel(self, text="STT", font=FONTS["badge"])
        self.stt_label.grid(row=0, column=4, padx=(SPACING["md"], 2), pady=pad_y)
        self.stt_machine_var = ctk.StringVar(value=stt_machine_label(stt_mode))
        self.stt_machine_menu = ctk.CTkOptionMenu(
            self,
            values=[label for _, label in STT_MACHINES],
            variable=self.stt_machine_var,
            width=88,
            height=30,
            font=FONTS["label"],
            dynamic_resizing=False,
            command=self._handle_stt_machine,
        )
        self.stt_machine_menu.grid(row=0, column=5, padx=gap, pady=pad_y)
        self.stt_model_var = ctk.StringVar(value=stt_model)
        self.stt_model_menu = ctk.CTkOptionMenu(
            self,
            values=stt_models_for(stt_mode, stt_model, self._transcriber_models),
            variable=self.stt_model_var,
            width=128,
            height=30,
            font=FONTS["label"],
            dynamic_resizing=False,
            command=self._handle_stt_model,
        )
        self.stt_model_menu.grid(row=0, column=6, padx=gap, pady=pad_y)

        # --- AI ---
        self.ai_label = ctk.CTkLabel(self, text="AI", font=FONTS["badge"])
        self.ai_label.grid(row=0, column=7, padx=(SPACING["md"], 2), pady=pad_y)
        # column 8 stretches; AI controls sit in a nested frame so the right-hand buttons stay pinned right.
        ai_box = ctk.CTkFrame(self, fg_color=COLORS["bg_transparent"])
        ai_box.grid(row=0, column=8, sticky="w", padx=0, pady=pad_y)
        self.ai_provider_var = ctk.StringVar(value=self._provider_label(provider))
        self.ai_provider_menu = ctk.CTkOptionMenu(
            ai_box,
            values=[label for _, label in AI_PROVIDERS],
            variable=self.ai_provider_var,
            width=88,
            height=30,
            font=FONTS["label"],
            dynamic_resizing=False,
            command=self._handle_ai_provider,
        )
        self.ai_provider_menu.pack(side="left", padx=gap)
        self.ai_model_var = ctk.StringVar(value=ai_model)
        self.ai_model_menu = ctk.CTkOptionMenu(
            ai_box,
            values=self._ai_values(),
            variable=self.ai_model_var,
            width=168,
            height=30,
            font=FONTS["label"],
            dynamic_resizing=False,
            command=self._handle_ai_model,
        )
        self.ai_model_menu.pack(side="left", padx=gap)

        # --- Restart hint (only shown when the running recording needs a restart) ---
        self.restart_button = ctk.CTkButton(
            self,
            text=RESTART_LABEL,
            width=230,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            command=self._handle_restart,
        )
        self.restart_button.grid(row=0, column=9, padx=gap, pady=pad_y)
        self.restart_button.grid_remove()

        # --- Theme + settings ---
        self.theme_button = ctk.CTkButton(
            self,
            text=self._theme_glyph(theme),
            width=34,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            command=self._handle_theme,
        )
        self.theme_button.grid(row=0, column=10, padx=gap, pady=pad_y)
        self.settings_button = ctk.CTkButton(
            self,
            text="⚙",
            width=34,
            height=30,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["chip"],
            command=self._handle_settings,
        )
        self.settings_button.grid(row=0, column=11, padx=(gap, SPACING["lg"]), pady=pad_y)

        self._apply_colors()

    # ------------------------------------------------------------------ styling
    def _apply_colors(self) -> None:
        """(Re)apply palette-dependent colors to state-driven widgets and plain menus."""
        on_accent = COLORS["on_accent"]
        if self._recording:
            self.rec_button.configure(
                fg_color=COLORS["btn_danger"],
                hover_color=COLORS["btn_danger_hover"],
                text_color=COLORS["accent_recording"],
            )
        else:
            self.rec_button.configure(
                fg_color=COLORS["accent_gemini"],
                hover_color=COLORS["accent_gemini_hover"],
                text_color=on_accent,
            )
        self._style_toggle(self.live_button, self._live)
        self._style_toggle(self.mic_button, self._mic)
        for menu in (
            self.profile_menu,
            self.stt_machine_menu,
            self.stt_model_menu,
            self.ai_provider_menu,
            self.ai_model_menu,
        ):
            menu.configure(
                fg_color=COLORS["bg_elevated"],
                button_color=COLORS["btn_secondary_hover"],
                button_hover_color=COLORS["border_subtle"],
                text_color=COLORS["text_primary"],
                dropdown_fg_color=COLORS["bg_surface"],
                dropdown_hover_color=COLORS["btn_secondary_hover"],
                dropdown_text_color=COLORS["text_primary"],
            )
        for label in (self.stt_label, self.ai_label):
            label.configure(text_color=COLORS["text_muted"])
        self.restart_button.configure(
            fg_color=COLORS["btn_paused"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["log_warning"],
        )
        for button in (self.theme_button, self.settings_button):
            button.configure(
                fg_color=COLORS["btn_neutral"],
                hover_color=COLORS["btn_neutral_hover"],
                text_color=COLORS["text_primary"],
            )

    @staticmethod
    def _style_toggle(button: ctk.CTkButton, enabled: bool) -> None:
        if enabled:
            button.configure(
                fg_color=COLORS["accent_live"],
                hover_color=COLORS["accent_live"],
                text_color=COLORS["on_accent"],
            )
        else:
            button.configure(
                fg_color=COLORS["btn_neutral"],
                hover_color=COLORS["btn_neutral_hover"],
                text_color=COLORS["text_muted"],
            )

    def refresh_theme(self) -> None:
        """Re-apply state-driven colors after the palette changed (generic recoloring handles the rest)."""
        self._apply_colors()

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _theme_glyph(theme: str) -> str:
        # The glyph shows the theme you will switch to.
        return "☀" if theme == "dark" else "☾"

    @staticmethod
    def _provider_label(provider: str) -> str:
        for provider_id, label in AI_PROVIDERS:
            if provider_id == provider:
                return label
        return AI_PROVIDERS[0][1]

    def _profile_name(self, profile_id: str) -> str:
        for pid, name in self._profiles:
            if pid == profile_id:
                return name
        return self._profiles[0][1] if self._profiles else "Профіль"

    def _profile_values(self) -> list[str]:
        return [name for _, name in self._profiles] + [MANAGE_PROFILES_LABEL]

    def _ai_values(self) -> list[str]:
        values = ai_models_for(self._provider, self._ai_model, self._gemini_models, self._claude_models)
        return values or [self._ai_model]

    # ------------------------------------------------------------------ state accessors
    @property
    def scale(self) -> float:
        """Return the current UI scale factor."""
        return self._scale

    @property
    def recording(self) -> bool:
        return self._recording

    @property
    def live(self) -> bool:
        return self._live

    @property
    def mic_enabled(self) -> bool:
        return self._mic

    @property
    def stt_mode(self) -> str:
        return self._stt_mode

    @property
    def stt_model(self) -> str:
        return self._stt_model

    @property
    def provider(self) -> str:
        return self._provider

    @property
    def ai_model(self) -> str:
        return self._ai_model

    @property
    def theme(self) -> str:
        return self._theme

    @property
    def restart_visible(self) -> bool:
        return self._restart_needed

    # ------------------------------------------------------------------ setters (state -> widgets)
    def set_scale(self, scale: float) -> float:
        """Scale command bar fonts and return the clamped scale factor."""
        clamped = clamp_widget_scale(scale)
        self._scale = clamped
        chip_font = scale_font(FONTS["chip"], clamped)
        label_font = scale_font(FONTS["label"], clamped)
        for button in (
            self.rec_button,
            self.live_button,
            self.mic_button,
            self.restart_button,
            self.theme_button,
            self.settings_button,
        ):
            button.configure(font=chip_font)
        for menu in (
            self.profile_menu,
            self.stt_machine_menu,
            self.stt_model_menu,
            self.ai_provider_menu,
            self.ai_model_menu,
        ):
            menu.configure(font=label_font)
        badge_font = scale_font(FONTS["badge"], clamped)
        self.stt_label.configure(font=badge_font)
        self.ai_label.configure(font=badge_font)
        return clamped

    def set_pipeline_ready(self, ready: bool) -> None:
        """Enable or disable the REC button (needs a running pipeline)."""
        self.rec_button.configure(state="normal" if ready else "disabled")

    def set_recording(self, recording: bool, elapsed_seconds: float = 0.0) -> None:
        """Switch the REC button between idle and recording appearance."""
        self._recording = bool(recording)
        self._elapsed_text = format_elapsed(elapsed_seconds if recording else 0)
        self.rec_button.configure(text=format_rec_button(self._recording, elapsed_seconds))
        self._apply_colors()

    def set_elapsed(self, elapsed_seconds: float) -> bool:
        """Update the REC timer; returns True when the label text changed (whole seconds)."""
        if not self._recording:
            return False
        text = format_elapsed(elapsed_seconds)
        if text == self._elapsed_text:
            return False
        self._elapsed_text = text
        self.rec_button.configure(text=format_rec_button(True, elapsed_seconds))
        return True

    def set_live(self, enabled: bool) -> None:
        self._live = bool(enabled)
        self.live_button.configure(text=format_toggle_label("Live", self._live))
        self._style_toggle(self.live_button, self._live)

    def set_mic_enabled(self, enabled: bool) -> None:
        self._mic = bool(enabled)
        self.mic_button.configure(text=format_toggle_label("Mic", self._mic))
        self._style_toggle(self.mic_button, self._mic)

    def set_profiles(self, profiles: Sequence[tuple[str, str]], active_profile_id: str) -> None:
        self._profiles = list(profiles)
        self._active_profile_id = active_profile_id
        self.profile_menu.configure(values=self._profile_values())
        self.profile_var.set(self._profile_name(active_profile_id))

    def set_stt(self, mode: str, model: str, transcriber_models: Sequence[str] | None = None) -> None:
        """Show the STT machine and its model (the model menu switches to that machine's choices)."""
        self._stt_mode = mode
        self._stt_model = model
        if transcriber_models is not None:
            self._transcriber_models = tuple(transcriber_models)
        self.stt_machine_var.set(stt_machine_label(mode))
        self.stt_model_menu.configure(values=stt_models_for(mode, model, self._transcriber_models))
        self.stt_model_var.set(model)

    def set_ai(
        self,
        provider: str,
        model: str,
        gemini_models: Sequence[str] | None = None,
        claude_models: Sequence[str] | None = None,
    ) -> None:
        """Show the AI provider and its model (the model menu lists the provider's models)."""
        self._provider = provider
        self._ai_model = model
        if gemini_models is not None:
            self._gemini_models = tuple(gemini_models)
        if claude_models is not None:
            self._claude_models = tuple(claude_models)
        self.ai_provider_var.set(self._provider_label(provider))
        self.ai_model_menu.configure(values=self._ai_values())
        self.ai_model_var.set(model)

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self.theme_button.configure(text=self._theme_glyph(theme))

    def set_restart_needed(self, needed: bool) -> None:
        """Show the 'apply and restart recording' action when the running recording is out of date."""
        self._restart_needed = bool(needed)
        if needed:
            self.restart_button.grid()
        else:
            self.restart_button.grid_remove()

    # ------------------------------------------------------------------ event handlers (widgets -> callbacks)
    def _handle_rec(self) -> None:
        if self._on_toggle_recording is not None:
            self._on_toggle_recording()

    def _handle_live(self) -> None:
        self.set_live(not self._live)
        if self._on_toggle_live is not None:
            self._on_toggle_live(self._live)

    def _handle_mic(self) -> None:
        self.set_mic_enabled(not self._mic)
        if self._on_toggle_mic is not None:
            self._on_toggle_mic(self._mic)

    def _handle_profile(self, name: str) -> None:
        if name == MANAGE_PROFILES_LABEL:
            # Restore the visible value; the manage entry is an action, not a choice.
            self.profile_var.set(self._profile_name(self._active_profile_id))
            if self._on_manage_profiles is not None:
                self._on_manage_profiles()
            return
        for profile_id, profile_name in self._profiles:
            if profile_name == name:
                self._active_profile_id = profile_id
                if self._on_select_profile is not None:
                    self._on_select_profile(profile_id)
                return

    def _handle_stt_machine(self, label: str) -> None:
        mode = stt_machine_id(label)
        if self._on_stt_change is not None:
            self._on_stt_change(mode, None)
        else:
            self.set_stt(mode, stt_models_for(mode, "", self._transcriber_models)[0])

    def _handle_stt_model(self, model: str) -> None:
        if self._on_stt_change is not None:
            self._on_stt_change(self._stt_mode, model)
        else:
            self.set_stt(self._stt_mode, model)

    def _handle_ai_provider(self, label: str) -> None:
        provider = "claude" if label.strip().lower() == "claude" else "gemini"
        if self._on_ai_change is not None:
            self._on_ai_change(provider, None)
        else:
            self.set_ai(
                provider,
                resolve_ai_model(provider, self._ai_model, self._gemini_models, self._claude_models),
            )

    def _handle_ai_model(self, model: str) -> None:
        if self._on_ai_change is not None:
            self._on_ai_change(self._provider, model)
        else:
            self.set_ai(self._provider, model)

    def _handle_restart(self) -> None:
        if self._on_restart_recording is not None:
            self._on_restart_recording()

    def _handle_theme(self) -> None:
        if self._on_toggle_theme is not None:
            self._on_toggle_theme()

    def _handle_settings(self) -> None:
        if self._on_open_settings is not None:
            self._on_open_settings()
