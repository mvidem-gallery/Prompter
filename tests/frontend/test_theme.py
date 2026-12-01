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


CSS_PATH = Path(__file__).resolve().parents[2] / "src" / "frontend" / "src" / "index.css"


def _css_palette(selector_re: str) -> dict[str, tuple[int, int, int]]:
    css = CSS_PATH.read_text(encoding="utf-8")
    block = re.search(selector_re + r"\s*\{(.*?)^\}", css, re.S | re.M)
    assert block, selector_re
    found = re.findall(r"--gemini-([a-z-]+):\s*(\d+)\s+(\d+)\s+(\d+);", block.group(1))
    return {name.replace("-", "_"): (int(r), int(g), int(b)) for name, r, g, b in found}


class PaletteTests(unittest.TestCase):
    def tearDown(self):
        theme.apply_palette("dark")

    def test_palettes_match_react_css_variables(self):
        css_dark = _css_palette(r':root,\s*:root\[data-theme="dark"\]')
        css_light = _css_palette(r':root\[data-theme="light"\]')
        self.assertEqual(set(css_dark), set(css_light))
        for name, css in (("dark", css_dark), ("light", css_light)):
            palette = {k: v for k, v in theme.PALETTES[name].items()}
            self.assertEqual(palette, css, msg=f"{name} palette differs from index.css")

    def test_colors_derive_from_palette_rgb(self):
        for name in theme.THEME_NAMES:
            colors = theme.build_colors(name)
            p = theme.PALETTES[name]
            self.assertEqual(colors["bg_app"], theme.rgb_hex(p["bg"]))
            self.assertEqual(colors["bg_surface"], theme.rgb_hex(p["surface"]))
            self.assertEqual(colors["bg_elevated"], theme.rgb_hex(p["elevated"]))
            self.assertEqual(colors["border_subtle"], theme.rgb_hex(p["border"]))
            self.assertEqual(colors["accent_gemini"], theme.rgb_hex(p["accent"]))
            self.assertEqual(colors["text_primary"], theme.rgb_hex(p["text"]))
            self.assertEqual(colors["text_muted"], theme.rgb_hex(p["muted"]))
            self.assertEqual(colors["accent_live"], theme.rgb_hex(p["success"]))
            self.assertEqual(colors["log_error"], theme.rgb_hex(p["danger"]))
            for key, value in colors.items():
                if value != "transparent":
                    self.assertRegex(value, HEX_COLOR_RE, msg=f"{name}:{key}")
        self.assertEqual(theme.build_colors("dark")["bg_app"], "#121315")
        self.assertEqual(theme.build_colors("light")["bg_app"], "#F4F6FA")
        self.assertEqual(theme.normalize_theme("nonsense"), "dark")

    def test_apply_palette_switches_tokens_in_place_and_maps_every_changed_color(self):
        colors_ref = theme.COLORS
        status_ref = theme.STATUS_STYLES
        color_map = theme.apply_palette("light")
        self.assertIs(theme.COLORS, colors_ref)
        self.assertIs(theme.STATUS_STYLES, status_ref)
        self.assertEqual(theme.current_theme(), "light")
        self.assertEqual(theme.COLORS["bg_app"], "#F4F6FA")
        self.assertEqual(theme.LOG_TAG_COLORS["ERROR"], theme.COLORS["log_error"])
        self.assertEqual(color_map["#121315"], "#F4F6FA")

        back = theme.apply_palette("dark")
        self.assertEqual(theme.COLORS["bg_app"], "#121315")
        self.assertEqual(back["#F4F6FA"], "#121315")

    def test_color_remap_is_unambiguous(self):
        """Tokens sharing a hex in one palette must share it in the other (hex-based live recoloring)."""
        for src, dst in (("dark", "light"), ("light", "dark")):
            a = {**theme.build_colors(src), **{f"status_{k}_{i}": c for k, v in theme.build_status_styles(src).items() for i, c in enumerate(v)}}
            b = {**theme.build_colors(dst), **{f"status_{k}_{i}": c for k, v in theme.build_status_styles(dst).items() for i, c in enumerate(v)}}
            seen: dict[str, str] = {}
            for key, hex_a in a.items():
                if not hex_a.startswith("#"):
                    continue
                if hex_a in seen:
                    self.assertEqual(seen[hex_a], b[key], msg=f"{src}->{dst}: {key} ({hex_a}) is ambiguous")
                seen[hex_a] = b[key]

    def test_light_palette_text_contrast_is_readable(self):
        def lum(rgb):
            def ch(c):
                c /= 255
                return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            r, g, b = rgb
            return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)

        def ratio(a, b):
            la, lb = sorted((lum(a), lum(b)), reverse=True)
            return (la + 0.05) / (lb + 0.05)

        for name in theme.THEME_NAMES:
            p = theme.PALETTES[name]
            for fg in ("text", "muted", "accent", "success", "danger"):
                self.assertGreaterEqual(ratio(p[fg], p["surface"]), 4.5, msg=f"{name}:{fg}")

    def test_recolor_widget_tree_remaps_nested_widgets(self):
        class Node:
            def __init__(self, children=(), **opts):
                self.opts = dict(opts)
                self.children = list(children)

            def cget(self, key):
                if key not in self.opts:
                    raise ValueError(key)
                return self.opts[key]

            def configure(self, **kw):
                self.opts.update(kw)

            def winfo_children(self):
                return self.children

        leaf = Node(fg_color="#1E1F22", text_color="#9DA3AA")
        keep = Node(fg_color="transparent")
        root = Node([Node([leaf]), keep], fg_color="#121315")
        color_map = theme.apply_palette("light")
        changed = theme.recolor_widget_tree(root, color_map)
        self.assertEqual(changed, 3)
        self.assertEqual(root.opts["fg_color"], "#F4F6FA")
        self.assertEqual(leaf.opts["fg_color"], "#FFFFFF")
        self.assertEqual(leaf.opts["text_color"], theme.COLORS["text_muted"])
        self.assertEqual(keep.opts["fg_color"], "transparent")


if __name__ == "__main__":
    unittest.main()
