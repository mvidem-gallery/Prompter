"""Centralized design tokens, typography, spacing, and status styles for Ecoute UI."""

from __future__ import annotations

from typing import Tuple

APPEARANCE_MODE = "dark"
COLOR_THEME = "dark-blue"

WINDOW_TITLE = "Ecoute — Помічник співбесіди (UA)"
WINDOW_SIZE = "1320x780"
WINDOW_MIN_SIZE: Tuple[int, int] = (980, 600)

COLORS = {
    # Surfaces
    "bg_transparent": "transparent",
    "bg_pill_idle": "#2B2F36",
    # Text
    "text_primary": "#F3F4F6",
    "text_secondary": "#C7D0DC",
    "text_muted": "#9AA5B4",
    "text_transcript": "#FFFCF2",
    "text_response": "#89B4FA",
    "text_log": "#D1D5DB",
    # Buttons
    "btn_secondary": "#2F3B4C",
    "btn_secondary_hover": "#3B4B61",
    "btn_danger": "#3A2D2D",
    "btn_danger_hover": "#523C3C",
    "btn_neutral": "#2A2F38",
    "btn_neutral_hover": "#38404D",
    "btn_paused": "#5C4415",
    "btn_error": "#521B1B",
    "btn_error_hover": "#6B2424",
    # Log levels
    "log_info": "#D1D5DB",
    "log_warning": "#FCD34D",
    "log_error": "#FCA5A5",
}

FONTS = {
    "title": ("Arial", 18, "bold"),
    "subtitle": ("Arial", 13),
    "section_title": ("Arial", 15, "bold"),
    "pill": ("Arial", 12, "bold"),
    "body": ("Arial", 13),
    "label": ("Arial", 12),
    "label_bold": ("Arial", 13, "bold"),
    "transcript": ("Arial", 17),
    "response": ("Arial", 18),
    "mono": ("Consolas", 12),
}

SPACING = {
    "xs": 4,
    "sm": 6,
    "md": 8,
    "lg": 10,
    "xl": 12,
    "xxl": 14,
    "corner_radius": 10,
    "pill_radius": 8,
    "pill_padx": 10,
    "pill_pady": 5,
}

STATUS_STYLES: dict[str, Tuple[str, str]] = {
    "idle": ("#2B2F36", "#9AA5B4"),
    "busy": ("#1C3554", "#7CC6FE"),
    "ok": ("#183B2B", "#6EE7B7"),
    "warn": ("#4A3512", "#FCD34D"),
    "error": ("#521B1B", "#FCA5A5"),
    "info": ("#2B2F36", "#D1D5DB"),
}

LOG_TAG_COLORS: dict[str, str] = {
    "INFO": COLORS["log_info"],
    "WARNING": COLORS["log_warning"],
    "ERROR": COLORS["log_error"],
}


def get_status_style(kind: str) -> Tuple[str, str]:
    """Return (background_hex, foreground_hex) for a status kind, defaulting to 'idle'."""
    return STATUS_STYLES.get(kind, STATUS_STYLES["idle"])
