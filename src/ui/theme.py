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

# React CSS variables (src/frontend/src/index.css) as RGB triples; hex colors are derived from these.
PALETTES: dict[str, dict[str, Tuple[int, int, int]]] = {
    "dark": {
        "bg": (18, 19, 21),
        "surface": (30, 31, 34),
        "elevated": (41, 43, 47),
        "hover": (54, 57, 62),
        "border": (64, 68, 74),
        "accent": (138, 180, 248),
        "accent_hover": (168, 199, 250),
        "purple": (197, 138, 249),
        "text": (232, 234, 237),
        "muted": (157, 163, 170),
        "code": (14, 15, 17),
        "user_bubble": (44, 46, 51),
        "success": (129, 201, 149),
        "warn": (253, 214, 99),
        "danger": (242, 139, 130),
    },
    "light": {
        "bg": (244, 246, 250),
        "surface": (255, 255, 255),
        "elevated": (236, 240, 246),
        "hover": (224, 229, 238),
        "border": (203, 209, 221),
        "accent": (26, 94, 200),
        "accent_hover": (18, 72, 160),
        "purple": (124, 58, 190),
        "text": (28, 31, 38),
        "muted": (82, 89, 102),
        "code": (22, 24, 28),
        "user_bubble": (226, 235, 252),
        "success": (22, 112, 56),
        "warn": (138, 90, 0),
        "danger": (183, 28, 28),
    },
}
THEME_NAMES: tuple[str, ...] = ("dark", "light")
DEFAULT_THEME = "dark"


def rgb_hex(rgb: Tuple[int, int, int]) -> str:
    """Convert an RGB triple to an uppercase #RRGGBB string."""
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _mix(fg: Tuple[int, int, int], bg: Tuple[int, int, int], alpha: float) -> Tuple[int, int, int]:
    """Blend fg over bg (like Tailwind `color/alpha`)."""
    r, g, b = (int(round(f * alpha + c * (1.0 - alpha))) for f, c in zip(fg, bg))
    return (r, g, b)


def normalize_theme(value: Any) -> str:
    """Return 'dark' or 'light' (anything else falls back to dark)."""
    clean = str(value or "").strip().lower()
    return clean if clean in THEME_NAMES else DEFAULT_THEME


def build_colors(name: str) -> dict[str, str]:
    """Build the COLORS token map for a palette name."""
    p = PALETTES[normalize_theme(name)]
    bg, surface, elevated = p["bg"], p["surface"], p["elevated"]
    return {
        "bg_transparent": "transparent",
        "bg_app": rgb_hex(bg),
        "bg_surface": rgb_hex(surface),
        "bg_elevated": rgb_hex(elevated),
        "bg_bubble_user": rgb_hex(p["user_bubble"]),
        "bg_bubble_assistant": rgb_hex(surface),
        "bg_bubble_voice": rgb_hex(elevated),
        "bg_code": rgb_hex(p["code"]),
        "bg_input": rgb_hex(surface),
        "bg_pill_idle": rgb_hex(elevated),
        "border_subtle": rgb_hex(p["border"]),
        "border_focus": rgb_hex(p["accent"]),
        "accent_gemini": rgb_hex(p["accent"]),
        "accent_gemini_hover": rgb_hex(p["accent_hover"]),
        "accent_gemini_muted": rgb_hex(_mix(p["accent"], surface, 0.25)),
        "accent_sparkle": rgb_hex(p["accent_hover"]),
        "accent_recording": rgb_hex(p["danger"]),
        "accent_live": rgb_hex(p["success"]),
        "accent_voice": rgb_hex(p["success"]),
        "text_primary": rgb_hex(p["text"]),
        "text_secondary": rgb_hex(p["text"]),
        "text_muted": rgb_hex(p["muted"]),
        "text_transcript": rgb_hex(p["text"]),
        "text_response": rgb_hex(p["accent"]),
        "text_code": "#E6EDF3",
        "text_math": rgb_hex(p["text"]),
        "text_log": rgb_hex(p["muted"]),
        "btn_secondary": rgb_hex(elevated),
        "btn_secondary_hover": rgb_hex(p["hover"]),
        "btn_danger": rgb_hex(_mix(p["danger"], surface, 0.2)),
        "btn_danger_hover": rgb_hex(_mix(p["danger"], surface, 0.32)),
        "btn_neutral": rgb_hex(elevated),
        "btn_neutral_hover": rgb_hex(p["hover"]),
        "btn_paused": rgb_hex(_mix(p["warn"], surface, 0.25)),
        "btn_error": rgb_hex(_mix(p["danger"], surface, 0.3)),
        "btn_error_hover": rgb_hex(_mix(p["danger"], surface, 0.42)),
        "log_info": rgb_hex(p["muted"]),
        "log_warning": rgb_hex(p["warn"]),
        "log_error": rgb_hex(p["danger"]),
        "on_accent": rgb_hex(bg),
    }


def build_status_styles(name: str) -> dict[str, Tuple[str, str]]:
    """Build the (background, foreground) status pill map for a palette name."""
    p = PALETTES[normalize_theme(name)]
    surface, elevated = p["surface"], p["elevated"]

    def pair(key: str) -> Tuple[str, str]:
        return (rgb_hex(_mix(p[key], surface, 0.2)), rgb_hex(p[key]))

    return {
        "idle": (rgb_hex(elevated), rgb_hex(p["muted"])),
        "busy": pair("accent"),
        "ok": pair("success"),
        "warn": pair("warn"),
        "error": pair("danger"),
        "info": (rgb_hex(elevated), rgb_hex(p["text"])),
    }


COLORS: dict[str, str] = build_colors(DEFAULT_THEME)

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

STATUS_STYLES: dict[str, Tuple[str, str]] = build_status_styles(DEFAULT_THEME)

LOG_TAG_COLORS: dict[str, str] = {
    "INFO": COLORS["log_info"],
    "WARNING": COLORS["log_warning"],
    "ERROR": COLORS["log_error"],
}

_current_theme = DEFAULT_THEME


def current_theme() -> str:
    """Return the name of the active palette."""
    return _current_theme


def apply_palette(name: str) -> dict[str, str]:
    """Switch the active palette in place and return `{old_hex: new_hex}` for re-coloring widgets.

    COLORS, STATUS_STYLES and LOG_TAG_COLORS are mutated in place so modules holding references see the update.
    """
    global _current_theme
    target = normalize_theme(name)
    old_values = list(COLORS.values()) + [c for pair in STATUS_STYLES.values() for c in pair]
    new_colors = build_colors(target)
    new_status = build_status_styles(target)
    new_values = list(new_colors.values()) + [c for pair in new_status.values() for c in pair]
    color_map: dict[str, str] = {}
    for old, new in zip(old_values, new_values):
        if old.startswith("#") and old.upper() != new.upper():
            color_map.setdefault(old.upper(), new)
    COLORS.clear()
    COLORS.update(new_colors)
    STATUS_STYLES.clear()
    STATUS_STYLES.update(new_status)
    LOG_TAG_COLORS.update(
        {"INFO": COLORS["log_info"], "WARNING": COLORS["log_warning"], "ERROR": COLORS["log_error"]}
    )
    _current_theme = target
    return color_map


_COLOR_OPTIONS: tuple[str, ...] = (
    "fg_color",
    "text_color",
    "hover_color",
    "border_color",
    "button_color",
    "button_hover_color",
    "dropdown_fg_color",
    "dropdown_hover_color",
    "dropdown_text_color",
    "progress_color",
    "scrollbar_button_color",
    "scrollbar_button_hover_color",
    "checkmark_color",
)


def recolor_widget_tree(root: Any, color_map: dict[str, str]) -> int:
    """Recursively remap color options of `root` and its descendants using `{old_hex: new_hex}`.

    Widgets exposing a `recolor(color_map)` method also get it called (for tags etc.).
    Returns the number of option updates applied; unsupported widgets are skipped.
    """
    changed = 0
    stack = [root]
    while stack:
        widget = stack.pop()
        updates: dict[str, str] = {}
        for option in _COLOR_OPTIONS:
            try:
                value = widget.cget(option)
            except Exception:
                continue
            if isinstance(value, str) and value.upper() in color_map:
                updates[option] = color_map[value.upper()]
        if updates:
            try:
                widget.configure(**updates)
                changed += len(updates)
            except Exception:
                pass
        recolor = getattr(widget, "recolor", None)
        if callable(recolor):
            try:
                recolor(color_map)
            except Exception:
                pass
        children: Any = ()
        try:
            children = widget.winfo_children()
        except Exception:
            children = getattr(widget, "children", ()) or ()
        if isinstance(children, dict):
            children = list(children.values())
        stack.extend(c for c in children if c is not None)
    return changed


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
