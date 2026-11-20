"""Unit tests for ui.rendering.formula_renderer segmentation, caching, fallback, and rendering."""

from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from ui.rendering.formula_renderer import (
    FormulaRenderer,
    SegmentKind,
    format_fallback,
    normalize_latex,
    segment_content,
)
from ui.theme import COLORS


class _FakePILImage:
    def __init__(self, width: int = 120, height: int = 40, mode: str = "RGBA"):
        self.width = width
        self.height = height
        self.mode = mode
        self.loaded = False

    def load(self):
        self.loaded = True

    def convert(self, mode: str):
        return _FakePILImage(self.width, self.height, mode)


class _FakeCTkImage:
    def __init__(self, light_image=None, dark_image=None, size=None):
        self.light_image = light_image
        self.dark_image = dark_image
        self.size = size


def _install_fake_render_modules(math_to_image_fn):
    """Build fake matplotlib, PIL, and customtkinter modules for sys.modules patching."""
    matplotlib_mod = types.ModuleType("matplotlib")
    mathtext_mod = types.ModuleType("matplotlib.mathtext")
    mathtext_mod.math_to_image = math_to_image_fn

    font_manager_mod = types.ModuleType("matplotlib.font_manager")

    class _FakeFontProperties:
        def __init__(self, size=12):
            self.size = size

    font_manager_mod.FontProperties = _FakeFontProperties
    matplotlib_mod.mathtext = mathtext_mod
    matplotlib_mod.font_manager = font_manager_mod

    pil_mod = types.ModuleType("PIL")
    pil_image_mod = types.ModuleType("PIL.Image")
    pil_image_mod.open = lambda buf: _FakePILImage(width=160, height=44, mode="RGB")
    pil_mod.Image = pil_image_mod

    ctk_mod = types.ModuleType("customtkinter")
    ctk_mod.CTkImage = _FakeCTkImage

    return {
        "matplotlib": matplotlib_mod,
        "matplotlib.mathtext": mathtext_mod,
        "matplotlib.font_manager": font_manager_mod,
        "PIL": pil_mod,
        "PIL.Image": pil_image_mod,
        "customtkinter": ctk_mod,
    }


class SegmentationTests(unittest.TestCase):
    def test_empty_and_plain_prose(self):
        self.assertEqual(segment_content(""), [])
        segs = segment_content("Hello world.")
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0].kind, SegmentKind.PROSE)
        self.assertEqual(segs[0].content, "Hello world.")

    def test_inline_and_block_math_delimiters(self):
        text = (
            "Energy is $E = mc^2$ and momentum is $p = mv$.\n"
            "$$\\int_0^\\infty e^{-x^2} dx = \\frac{\\sqrt{\\pi}}{2}$$\n"
            "Also:\n"
            "\\[a^2 + b^2 = c^2\\]"
        )
        segs = segment_content(text)
        kinds = [s.kind for s in segs]
        self.assertEqual(
            kinds,
            [
                SegmentKind.PROSE,
                SegmentKind.INLINE_MATH,
                SegmentKind.PROSE,
                SegmentKind.INLINE_MATH,
                SegmentKind.PROSE,
                SegmentKind.BLOCK_MATH,
                SegmentKind.PROSE,
                SegmentKind.BLOCK_MATH,
            ],
        )
        self.assertEqual(segs[1].content, "E = mc^2")
        self.assertEqual(segs[3].content, "p = mv")
        self.assertIn("\\int_0^\\infty", segs[5].content)
        self.assertEqual(segs[7].content, "a^2 + b^2 = c^2")

    def test_currency_and_escaped_dollars_stay_prose(self):
        text = r"It costs $5 and $10, and escaped \$x\$ is literal."
        segs = segment_content(text)
        self.assertEqual(len(segs), 1)
        self.assertEqual(segs[0].kind, SegmentKind.PROSE)
        self.assertEqual(segs[0].content, text)

    def test_code_blocks_and_inline_code_protect_math_delimiters(self):
        text = (
            "Use `$HOME` in shell.\n"
            "```python\n"
            "price = '$100'\n"
            "formula = '$$x^2$$'\n"
            "```\n"
            "Then $x + 1$."
        )
        segs = segment_content(text)
        self.assertEqual(
            [s.kind for s in segs],
            [
                SegmentKind.PROSE,
                SegmentKind.CODE_BLOCK,
                SegmentKind.PROSE,
                SegmentKind.INLINE_MATH,
                SegmentKind.PROSE,
            ],
        )
        self.assertEqual(segs[1].language, "python")
        self.assertIn("$$x^2$$", segs[1].content)
        self.assertEqual(segs[3].content, "x + 1")

    def test_unclosed_streaming_code_block(self):
        text = "Intro\n```sql\nSELECT * FROM users WHERE x = '$1'"
        segs = segment_content(text)
        self.assertEqual([s.kind for s in segs], [SegmentKind.PROSE, SegmentKind.CODE_BLOCK])
        self.assertEqual(segs[1].language, "sql")
        self.assertIn("SELECT * FROM users", segs[1].content)


class FormulaRendererTests(unittest.TestCase):
    def test_fallback_when_matplotlib_unavailable(self):
        renderer = FormulaRenderer()
        with patch.dict(
            sys.modules,
            {"matplotlib": None, "matplotlib.mathtext": None, "PIL": None},
        ):
            self.assertFalse(renderer.is_matplotlib_available())
            res = renderer.render(r"\frac{a}{b}", display_mode=True)

        self.assertFalse(res.is_rendered)
        self.assertIsNone(res.pil_image)
        self.assertIsNone(res.ctk_image)
        self.assertEqual(res.fallback_text, format_fallback(r"\frac{a}{b}", True))
        self.assertIsNotNone(res.error)

    def test_fallback_on_malformed_latex_and_empty_input(self):
        calls = []

        def _failing_math_to_image(expr, buf, **kwargs):
            calls.append(expr)
            raise ValueError("ParseFatalException: Unknown symbol")

        fake_mods = _install_fake_render_modules(_failing_math_to_image)
        renderer = FormulaRenderer()
        with patch.dict(sys.modules, fake_mods):
            bad = renderer.render(r"\invalid{", display_mode=False)
            empty = renderer.render("   ", display_mode=False)

        self.assertFalse(bad.is_rendered)
        self.assertEqual(bad.fallback_text, r"\invalid")
        self.assertIn("Unknown symbol", bad.error)
        self.assertFalse(empty.is_rendered)
        self.assertIn("Empty", empty.error)
        self.assertEqual(len(calls), 1)

    def test_high_dpi_image_rendering_and_caching(self):
        render_calls = []

        def _ok_math_to_image(expr, buf, **kwargs):
            render_calls.append((expr, kwargs))
            buf.write(b"fake-png-bytes")

        fake_mods = _install_fake_render_modules(_ok_math_to_image)
        renderer = FormulaRenderer(dpi=220, scale=2.0, max_cache_size=2)

        with patch.dict(sys.modules, fake_mods):
            self.assertTrue(renderer.is_matplotlib_available())
            first = renderer.render("E = mc^2", display_mode=False)
            second = renderer.render("E = mc^2", display_mode=False)
            block = renderer.render("E = mc^2", display_mode=True)

        self.assertTrue(first.is_rendered)
        self.assertIsNotNone(first.pil_image)
        self.assertIsNotNone(first.ctk_image)
        self.assertEqual((first.width, first.height), (80, 22))
        self.assertEqual(first.ctk_image.size, (80, 22))
        self.assertIs(first, second)
        self.assertIsNot(first, block)
        self.assertEqual(renderer.cache_hits, 1)
        self.assertEqual(renderer.cache_misses, 2)
        self.assertEqual(len(render_calls), 2)
        self.assertEqual(render_calls[0][1]["dpi"], 220)
        self.assertEqual(render_calls[0][1]["color"], COLORS["text_math"])

        # LRU eviction check (max_cache_size=2)
        with patch.dict(sys.modules, fake_mods):
            renderer.render("a + b", display_mode=False)
        self.assertEqual(renderer.cache_size, 2)

        renderer.clear_cache()
        self.assertEqual(renderer.cache_size, 0)
        self.assertEqual(renderer.cache_hits, 0)
        self.assertEqual(renderer.cache_misses, 0)

    def test_render_segments_attaches_formulas_only_to_math(self):
        def _ok_math_to_image(expr, buf, **kwargs):
            buf.write(b"fake-png")

        fake_mods = _install_fake_render_modules(_ok_math_to_image)
        renderer = FormulaRenderer()
        with patch.dict(sys.modules, fake_mods):
            paired = renderer.render_segments("Solve $x^2 = 4$:\n$$x = \\pm 2$$")

        self.assertEqual(len(paired), 4)
        self.assertIsNone(paired[0][1])
        self.assertTrue(paired[1][1].is_rendered)
        self.assertFalse(paired[1][1].display_mode)
        self.assertIsNone(paired[2][1])
        self.assertTrue(paired[3][1].is_rendered)
        self.assertTrue(paired[3][1].display_mode)

    def test_normalize_latex_macros_for_mathtext(self):
        self.assertEqual(normalize_latex(r"\text{H}_2\text{O}"), r"\mathrm{H}_2\mathrm{O}")
        self.assertEqual(normalize_latex(r"\textbf{v} + \textit{i}"), r"\mathbf{v} + \mathit{i}")
        self.assertEqual(normalize_latex(r"\dfrac{a}{b} + \tfrac{1}{2}"), r"\frac{a}{b} + \frac{1}{2}")
        self.assertEqual(normalize_latex(r"A \implies B \iff C \to D"), r"A \Rightarrow B \Leftrightarrow C \rightarrow D")
        self.assertEqual(normalize_latex(r"x \le y \ge z \ne 0"), r"x \leq y \geq z \neq 0")

    def test_render_passes_normalized_latex_to_mathtext(self):
        captured = []

        def _capture_math_to_image(expr, buf, **kwargs):
            captured.append(expr)
            buf.write(b"fake-png")

        fake_mods = _install_fake_render_modules(_capture_math_to_image)
        renderer = FormulaRenderer()
        with patch.dict(sys.modules, fake_mods):
            res = renderer.render(r"\text{H} = -\sum p_i \log p_i", display_mode=True)

        self.assertTrue(res.is_rendered)
        self.assertEqual(captured, [r"$\mathrm{H} = -\sum p_i \log p_i$"])

    def test_format_fallback_humanizes_latex_to_unicode(self):
        self.assertEqual(format_fallback(r"\text{H}_2\text{O}"), "H₂O")
        self.assertEqual(format_fallback(r"\dfrac{a}{b} \implies c", display_mode=True), "a/b ⇒ c")
        self.assertEqual(format_fallback(r"\alpha + \beta \leq \gamma"), "α + β ≤ γ")
        self.assertEqual(format_fallback(r"x^{2} + y_{1} \to \infty"), "x² + y₁ → ∞")
        self.assertNotIn("$", format_fallback(r"\text{Force} = m \cdot a"))


if __name__ == "__main__":
    unittest.main()
