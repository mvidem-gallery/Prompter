"""Unit tests for ui.theme design tokens and helpers."""

from pathlib import Path
import re
import sys
import unittest

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from ui import theme

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class ThemeTests(unittest.TestCase):
    def test_window_defaults_are_valid(self):
        self.assertEqual(theme.APPEARANCE_MODE, "dark")
        self.assertEqual(theme.COLOR_THEME, "dark-blue")
        self.assertIsInstance(theme.WINDOW_TITLE, str)
        self.assertTrue(len(theme.WINDOW_TITLE) > 0)
        self.assertRegex(theme.WINDOW_SIZE, r"^\d+x\d+$")
        self.assertEqual(len(theme.WINDOW_MIN_SIZE), 2)
        self.assertGreater(theme.WINDOW_MIN_SIZE[0], 0)
        self.assertGreater(theme.WINDOW_MIN_SIZE[1], 0)

    def test_colors_are_valid_hex_or_transparent(self):
        expected_keys = {
            "bg_transparent",
            "bg_app",
            "bg_surface",
            "bg_elevated",
            "bg_bubble_user",
            "bg_code",
            "bg_pill_idle",
            "border_subtle",
            "accent_gemini",
            "text_primary",
            "text_secondary",
            "text_muted",
            "text_transcript",
            "text_response",
            "text_log",
            "btn_secondary",
            "btn_secondary_hover",
            "btn_danger",
            "btn_danger_hover",
            "btn_neutral",
            "btn_neutral_hover",
            "btn_paused",
            "btn_error",
            "btn_error_hover",
            "log_info",
            "log_warning",
            "log_error",
        }
        self.assertTrue(expected_keys.issubset(theme.COLORS.keys()))
        for key, value in theme.COLORS.items():
            if value == "transparent":
                continue
            self.assertRegex(
                value,
                HEX_COLOR_RE,
                msg=f"Color token '{key}' has invalid hex value: {value}",
            )

    def test_fonts_and_spacing_tokens(self):
        for font_key in (
            "title",
            "subtitle",
            "section_title",
            "pill",
            "transcript",
            "response",
            "chat_user",
            "chat_assistant",
            "chat_input",
            "chip",
            "code",
            "mono",
        ):
            self.assertIn(font_key, theme.FONTS)
            self.assertIsInstance(theme.FONTS[font_key], tuple)
            self.assertGreaterEqual(len(theme.FONTS[font_key]), 2)

        for spacing_key in (
            "xs",
            "sm",
            "md",
            "lg",
            "xl",
            "xxl",
            "corner_radius",
            "pill_radius",
            "card_radius",
            "bubble_radius",
            "composer_radius",
            "chip_radius",
            "code_radius",
        ):
            self.assertIn(spacing_key, theme.SPACING)
            self.assertIsInstance(theme.SPACING[spacing_key], int)
            self.assertGreater(theme.SPACING[spacing_key], 0)

    def test_status_styles_and_lookup(self):
        for kind in ("idle", "busy", "ok", "warn", "error", "info"):
            self.assertIn(kind, theme.STATUS_STYLES)
            bg, fg = theme.STATUS_STYLES[kind]
            self.assertRegex(bg, HEX_COLOR_RE)
            self.assertRegex(fg, HEX_COLOR_RE)
            self.assertEqual(theme.get_status_style(kind), (bg, fg))

        self.assertEqual(theme.get_status_style("unknown-kind"), theme.STATUS_STYLES["idle"])

    def test_log_tag_colors(self):
        self.assertEqual(set(theme.LOG_TAG_COLORS.keys()), {"INFO", "WARNING", "ERROR"})
        for color in theme.LOG_TAG_COLORS.values():
            self.assertRegex(color, HEX_COLOR_RE)


if __name__ == "__main__":
    unittest.main()
