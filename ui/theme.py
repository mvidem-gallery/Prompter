"""Centralized design tokens, typography, spacing, and status styles for Prompter UI."""

from __future__ import annotations

import math
from typing import Any, Tuple

APPEARANCE_MODE = "dark"
COLOR_THEME = "dark-blue"

WIDGET_SCALE_MIN = 0.75
WIDGET_SCALE_MAX = 1.60
DEFAULT_WIDGET_SCALES: dict[str, float] = {
    "header": 1.0,
    "toolbar": 1.0,
    "transcript": 1.0,
    "chat": 1.0,
    "composer": 1.0,
    "logs": 1.0,
}

WINDOW_TITLE = "Prompter — AI Assistant & Live Transcript"
WINDOW_SIZE = "1360x820"
WINDOW_MIN_SIZE: Tuple[int, int] = (980, 620)

COLORS = {
    # Gemini-inspired dark surfaces
    "bg_transparent": "transparent",
    "bg_app": "#131314",
    "bg_surface": "#1E1F20",
    "bg_elevated": "#282A2C",
    "bg_bubble_user": "#282A2C",
    "bg_bubble_assistant": "#1E1F20",
    "bg_bubble_voice": "#202833",
    "bg_code": "#0D1117",
    "bg_input": "#1E1F20",
    "bg_pill_idle": "#282A2C",
    # Borders & dividers
    "border_subtle": "#333537",
    "border_focus": "#8AB4F8",
    # Gemini accents & status indicators
    "accent_gemini": "#8AB4F8",
    "accent_gemini_hover": "#A8C7FA",
    "accent_gemini_muted": "#1B3A5C",
    "accent_sparkle": "#A8C7FA",
    "accent_recording": "#F28B82",
    "accent_live": "#81C995",
    "accent_voice": "#81C995",
    # Text
    "text_primary": "#E3E3E3",
    "text_secondary": "#C4C7C5",
    "text_muted": "#8E918F",
    "text_transcript": "#F1F3F4",
    "text_response": "#A8C7FA",
    "text_code": "#E6EDF3",
    "text_math": "#F1F3F4",
    "text_log": "#C4C7C5",
    # Buttons
    "btn_secondary": "#282A2C",
    "btn_secondary_hover": "#37393C",
    "btn_danger": "#3C2525",
    "btn_danger_hover": "#533131",
    "btn_neutral": "#282A2C",
    "btn_neutral_hover": "#37393C",
    "btn_paused": "#4E3A16",
    "btn_error": "#521B1B",
    "btn_error_hover": "#6B2424",
    # Log levels
    "log_info": "#C4C7C5",
    "log_warning": "#FCD34D",
    "log_error": "#F28B82",
}

FONTS = {
    "title": ("Segoe UI", 18, "bold"),
    "subtitle": ("Segoe UI", 12),
    "section_title": ("Segoe UI", 15, "bold"),
    "pill": ("Segoe UI", 12, "bold"),
    "body": ("Segoe UI", 13),
    "label": ("Segoe UI", 12),
    "label_bold": ("Segoe UI", 13, "bold"),
    "transcript": ("Segoe UI", 15),
    "response": ("Segoe UI", 15),
    "chat_user": ("Segoe UI", 14),
    "chat_assistant": ("Segoe UI", 14),
    "chat_voice": ("Segoe UI", 14),
    "chat_heading": ("Segoe UI", 15, "bold"),
    "chat_input": ("Segoe UI", 14),
    "chip": ("Segoe UI", 12, "bold"),
    "badge": ("Segoe UI", 11, "bold"),
    "caption": ("Segoe UI", 11),
    "code": ("Consolas", 12),
    "mono": ("Consolas", 12),
}

SPACING = {
    "xs": 4,
    "sm": 6,
    "md": 8,
    "lg": 10,
    "xl": 12,
    "xxl": 14,
    "corner_radius": 12,
    "pill_radius": 10,
    "pill_padx": 10,
    "pill_pady": 5,
    "card_radius": 16,
    "bubble_radius": 18,
    "composer_radius": 24,
    "chip_radius": 14,
    "code_radius": 10,
    "card_pad": 16,
    "bubble_padx": 16,
    "bubble_pady": 12,
    "section_gap": 16,
    "message_gap": 14,
}

STATUS_STYLES: dict[str, Tuple[str, str]] = {
    "idle": ("#282A2C", "#8E918F"),
    "busy": ("#1B3A5C", "#8AB4F8"),
    "ok": ("#183B2B", "#81C995"),
    "warn": ("#4A3512", "#FCD34D"),
    "error": ("#521B1B", "#F28B82"),
    "info": ("#282A2C", "#C4C7C5"),
}

LOG_TAG_COLORS: dict[str, str] = {
    "INFO": COLORS["log_info"],
    "WARNING": COLORS["log_warning"],
    "ERROR": COLORS["log_error"],
}


def get_status_style(kind: str) -> Tuple[str, str]:
    """Return (background_hex, foreground_hex) for a status kind, defaulting to 'idle'."""
    return STATUS_STYLES.get(kind, STATUS_STYLES["idle"])


def clamp_widget_scale(value: Any, default: float = 1.0) -> float:
    """Clamp a widget scale factor to [WIDGET_SCALE_MIN, WIDGET_SCALE_MAX]."""
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        numeric = default
    if math.isnan(numeric) or math.isinf(numeric):
        numeric = default
    return max(WIDGET_SCALE_MIN, min(WIDGET_SCALE_MAX, numeric))


def scale_font(font: Tuple[Any, ...], scale: float) -> Tuple[Any, ...]:
    """Return a font tuple with its point size scaled and clamped to >= 8."""
    clamped = clamp_widget_scale(scale)
    if len(font) < 2:
        return font
    family = font[0]
    base_size = int(font[1])
    scaled_size = max(8, int(round(base_size * clamped)))
    return (family, scaled_size, *font[2:])
