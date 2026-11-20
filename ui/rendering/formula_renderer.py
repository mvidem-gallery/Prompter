"""Text segmentation and LaTeX formula rendering for Prompter's Gemini-style UI."""

from __future__ import annotations

import io
import re
from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum
from typing import Any, List, Optional, Tuple

from ui.theme import COLORS, clamp_widget_scale


class SegmentKind(str, Enum):
    """Supported content segment types produced by :func:`segment_content`."""

    PROSE = "prose"
    CODE_BLOCK = "code_block"
    INLINE_MATH = "inline_math"
    BLOCK_MATH = "block_math"


@dataclass(frozen=True)
class ContentSegment:
    """A typed slice of a chat message."""

    kind: SegmentKind
    content: str
    language: str = ""
    raw: str = ""


@dataclass(frozen=True)
class RenderedFormula:
    """Result of rendering a LaTeX math expression (or its plain-text fallback)."""

    latex: str
    display_mode: bool
    pil_image: Optional[Any] = None
    ctk_image: Optional[Any] = None
    width: int = 0
    height: int = 0
    fallback_text: str = ""
    error: Optional[str] = None

    @property
    def is_rendered(self) -> bool:
        """Return True when a rasterized image is available."""
        return self.pil_image is not None


_SEGMENT_PATTERN = re.compile(
    r"(?P<code_block>```(?P<code_lang>[^\n`]*)\n(?P<code_body>.*?)(?:\n```|```|\Z))"
    r"|(?P<inline_code>`[^`\n]+?`)"
    r"|(?P<block_dollar>\$\$(?P<block_dollar_body>.+?)\$\$)"
    r"|(?P<block_bracket>\\\[(?P<block_bracket_body>.+?)\\\])"
    r"|(?P<inline_math>(?<!\\)\$(?!\$)(?!\s)(?P<inline_math_body>(?:[^$\\\n]|\\.)+?)(?<!\s)(?<!\\)\$(?!\d))",
    re.DOTALL,
)


_SUPERSCRIPT_MAP = str.maketrans("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")
_SUBSCRIPT_MAP = str.maketrans("0123456789+-=()aeox", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓ")
_SUPERSCRIPT_CHARS = set("0123456789+-=()ni")
_SUBSCRIPT_CHARS = set("0123456789+-=()aeox")

_LATEX_SYMBOL_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    (r"\\implies\b", "⇒"),
    (r"\\iff\b", "⇔"),
    (r"\\Rightarrow\b", "⇒"),
    (r"\\Leftrightarrow\b", "⇔"),
    (r"\\Leftarrow\b", "⇐"),
    (r"\\rightarrow\b", "→"),
    (r"\\to\b", "→"),
    (r"\\leftarrow\b", "←"),
    (r"\\gets\b", "←"),
    (r"\\leftrightarrow\b", "↔"),
    (r"\\mapsto\b", "↦"),
    (r"\\leq\b|\\le\b", "≤"),
    (r"\\geq\b|\\ge\b", "≥"),
    (r"\\neq\b|\\ne\b", "≠"),
    (r"\\approx\b", "≈"),
    (r"\\equiv\b", "≡"),
    (r"\\sim\b", "∼"),
    (r"\\times\b", "×"),
    (r"\\div\b", "÷"),
    (r"\\cdotp\b|\\cdot\b", "·"),
    (r"\\pm\b", "±"),
    (r"\\mp\b", "∓"),
    (r"\\infty\b", "∞"),
    (r"\\partial\b", "∂"),
    (r"\\nabla\b", "∇"),
    (r"\\sum\b", "∑"),
    (r"\\prod\b", "∏"),
    (r"\\int\b", "∫"),
    (r"\\forall\b", "∀"),
    (r"\\exists\b", "∃"),
    (r"\\notin\b", "∉"),
    (r"\\in\b", "∈"),
    (r"\\subseteq\b", "⊆"),
    (r"\\subset\b", "⊂"),
    (r"\\cup\b", "∪"),
    (r"\\cap\b", "∩"),
    (r"\\emptyset\b|\\varnothing\b", "∅"),
    (r"\\land\b|\\wedge\b", "∧"),
    (r"\\lor\b|\\vee\b", "∨"),
    (r"\\lnot\b|\\neg\b", "¬"),
    (r"\\therefore\b", "∴"),
    (r"\\because\b", "∵"),
    (r"\\degree\b", "°"),
    (r"\\ldots\b|\\cdots\b|\\dots\b", "…"),
    # Greek lowercase
    (r"\\alpha\b", "α"),
    (r"\\beta\b", "β"),
    (r"\\gamma\b", "γ"),
    (r"\\delta\b", "δ"),
    (r"\\varepsilon\b|\\epsilon\b", "ε"),
    (r"\\zeta\b", "ζ"),
    (r"\\eta\b", "η"),
    (r"\\vartheta\b|\\theta\b", "θ"),
    (r"\\iota\b", "ι"),
    (r"\\kappa\b", "κ"),
    (r"\\lambda\b", "λ"),
    (r"\\mu\b", "μ"),
    (r"\\nu\b", "ν"),
    (r"\\xi\b", "ξ"),
    (r"\\pi\b", "π"),
    (r"\\rho\b", "ρ"),
    (r"\\sigma\b", "σ"),
    (r"\\tau\b", "τ"),
    (r"\\upsilon\b", "υ"),
    (r"\\varphi\b|\\phi\b", "φ"),
    (r"\\chi\b", "χ"),
    (r"\\psi\b", "ψ"),
    (r"\\omega\b", "ω"),
    # Greek uppercase
    (r"\\Gamma\b", "Γ"),
    (r"\\Delta\b", "Δ"),
    (r"\\Theta\b", "Θ"),
    (r"\\Lambda\b", "Λ"),
    (r"\\Xi\b", "Ξ"),
    (r"\\Pi\b", "Π"),
    (r"\\Sigma\b", "Σ"),
    (r"\\Phi\b", "Φ"),
    (r"\\Psi\b", "Ψ"),
    (r"\\Omega\b", "Ω"),
)

_MATHBB_MAP = {
    "R": "ℝ",
    "N": "ℕ",
    "Z": "ℤ",
    "Q": "ℚ",
    "C": "ℂ",
}


def normalize_latex(latex: str) -> str:
    """Normalize common LaTeX macros into forms supported by matplotlib.mathtext."""
    text = latex.strip()
    if not text:
        return ""

    # Strip display/text style hints unsupported by mathtext
    text = re.sub(r"\\(?:displaystyle|textstyle)\b\s*", "", text)

    # Text/font wrapper macros -> mathtext equivalents
    text = re.sub(r"\\(?:text|textrm|operatorname)\s*\{", r"\\mathrm{", text)
    text = re.sub(r"\\textbf\s*\{", r"\\mathbf{", text)
    text = re.sub(r"\\textit\s*\{", r"\\mathit{", text)
    text = re.sub(r"\\texttt\s*\{", r"\\mathtt{", text)

    # Fraction variants -> \frac
    text = re.sub(r"\\[dt]frac\b", r"\\frac", text)

    # Arrows, logic, relations, punctuation
    text = re.sub(r"\\implies\b", r"\\Rightarrow", text)
    text = re.sub(r"\\iff\b", r"\\Leftrightarrow", text)
    text = re.sub(r"\\to\b", r"\\rightarrow", text)
    text = re.sub(r"\\gets\b", r"\\leftarrow", text)
    text = re.sub(r"\\land\b", r"\\wedge", text)
    text = re.sub(r"\\lor\b", r"\\vee", text)
    text = re.sub(r"\\lnot\b", r"\\neg", text)
    text = re.sub(r"\\le\b", r"\\leq", text)
    text = re.sub(r"\\ge\b", r"\\geq", text)
    text = re.sub(r"\\ne\b", r"\\neq", text)
    text = re.sub(r"\\cdotp\b", r"\\cdot", text)
    text = re.sub(r"\\dots\b", r"\\ldots", text)
    return text


def _wrap_frac_part(part: str) -> str:
    stripped = part.strip()
    if not stripped:
        return ""
    if any(ch in stripped for ch in (" ", "+", "-", "*", "/")):
        return f"({stripped})"
    return stripped


def _replace_braced_command(text: str, cmd_pattern: str, replacer) -> str:
    """Replace `\\cmd{...}` with balanced-brace extraction."""
    pattern = re.compile(cmd_pattern + r"\s*\{")
    while True:
        match = pattern.search(text)
        if not match:
            break
        start = match.start()
        brace_start = match.end() - 1
        depth = 0
        end = -1
        for idx in range(brace_start, len(text)):
            ch = text[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = idx
                    break
        if end == -1:
            break
        inner = text[brace_start + 1 : end]
        text = text[:start] + replacer(inner) + text[end + 1 :]
    return text


def _replace_fracs(text: str) -> str:
    """Convert `\\frac{a}{b}` / `\\dfrac{a}{b}` / `\\tfrac{a}{b}` into readable fractions."""
    pattern = re.compile(r"\\(?:d|t)?frac\s*\{")
    while True:
        match = pattern.search(text)
        if not match:
            break
        start = match.start()
        idx = match.end() - 1
        parts: List[str] = []
        valid = True
        for _ in range(2):
            while idx < len(text) and text[idx].isspace():
                idx += 1
            if idx >= len(text) or text[idx] != "{":
                valid = False
                break
            depth = 0
            end = -1
            for j in range(idx, len(text)):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        end = j
                        break
            if end == -1:
                valid = False
                break
            parts.append(text[idx + 1 : end])
            idx = end + 1
        if not valid:
            break
        num = _wrap_frac_part(parts[0])
        den = _wrap_frac_part(parts[1])
        text = text[:start] + f"{num}/{den}" + text[idx:]
    return text


def format_fallback(latex: str, display_mode: bool = False) -> str:
    """Convert a LaTeX expression into human-readable Unicode text for fallback display."""
    _ = display_mode  # Reserved for caller compatibility
    text = latex.strip()
    if not text:
        return ""

    # Strip display/sizing wrappers
    text = re.sub(r"\\(?:displaystyle|textstyle)\b\s*", "", text)
    text = re.sub(r"\\(?:left|right)\s*\.", "", text)
    text = re.sub(r"\\(?:left|right)\s*", "", text)

    # Unwrap text/font commands
    for cmd in (
        r"\\text",
        r"\\textrm",
        r"\\textbf",
        r"\\textit",
        r"\\texttt",
        r"\\mathrm",
        r"\\mathbf",
        r"\\mathit",
        r"\\mathtt",
        r"\\operatorname",
    ):
        text = _replace_braced_command(text, cmd, lambda inner: inner)

    # Blackboard bold sets like \mathbb{R}
    text = _replace_braced_command(
        text,
        r"\\mathbb",
        lambda inner: _MATHBB_MAP.get(inner.strip(), inner.strip()),
    )

    # Fractions and roots
    text = _replace_fracs(text)
    text = _replace_braced_command(
        text,
        r"\\sqrt",
        lambda inner: f"√({inner.strip()})" if len(inner.strip()) > 1 else f"√{inner.strip()}",
    )

    # Replace LaTeX symbols and Greek letters
    for pattern, symbol in _LATEX_SYMBOL_REPLACEMENTS:
        text = re.sub(pattern, symbol, text)

    # Spacing commands
    text = re.sub(r"\\!", "", text)
    text = re.sub(r"\\(?:,|;|:|quad|qquad|\s)", " ", text)

    # Escaped punctuation
    for esc, plain in ((r"\{", "{"), (r"\}", "}"), (r"\%", "%"), (r"\$", "$"), (r"\_", "_")):
        text = text.replace(esc, plain)

    # Unicode superscripts / subscripts for braced or single-char tokens
    def _sub_sup(match: re.Match[str]) -> str:
        kind = match.group(1)
        body = match.group(2)
        if kind == "^":
            if all(ch in _SUPERSCRIPT_CHARS for ch in body):
                return body.translate(_SUPERSCRIPT_MAP)
            return f"^{body}" if len(body) == 1 else f"^({body})"
        if all(ch in _SUBSCRIPT_CHARS for ch in body):
            return body.translate(_SUBSCRIPT_MAP)
        return f"_{body}" if len(body) == 1 else f"_({body})"

    text = re.sub(r"(\^|_)\{([^{}]+)\}", _sub_sup, text)
    text = re.sub(r"(\^|_)([A-Za-z0-9])", _sub_sup, text)

    # Clean remaining braces and collapse extra whitespace
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _append_prose(segments: List[ContentSegment], text: str) -> None:
    if not text:
        return
    if segments and segments[-1].kind == SegmentKind.PROSE:
        prev = segments[-1]
        segments[-1] = ContentSegment(
            kind=SegmentKind.PROSE,
            content=prev.content + text,
            raw=prev.raw + text,
        )
    else:
        segments.append(
            ContentSegment(kind=SegmentKind.PROSE, content=text, raw=text)
        )


def segment_content(text: str) -> List[ContentSegment]:
    """Segment markdown/LaTeX text into prose, code blocks, inline math, and block math.

    Code blocks (```` ```...``` ````) and inline code spans (`` `...` ``) protect
    their contents from math delimiter parsing.
    """
    if not text:
        return []

    normalized = text.replace("\r\n", "\n")
    segments: List[ContentSegment] = []
    cursor = 0

    for match in _SEGMENT_PATTERN.finditer(normalized):
        start, end = match.span()
        if start > cursor:
            _append_prose(segments, normalized[cursor:start])

        raw = match.group(0)
        if match.group("code_block") is not None:
            lang = (match.group("code_lang") or "").strip()
            body = match.group("code_body") or ""
            segments.append(
                ContentSegment(
                    kind=SegmentKind.CODE_BLOCK,
                    content=body,
                    language=lang,
                    raw=raw,
                )
            )
        elif match.group("inline_code") is not None:
            _append_prose(segments, raw)
        elif match.group("block_dollar") is not None:
            body = (match.group("block_dollar_body") or "").strip()
            if body:
                segments.append(
                    ContentSegment(
                        kind=SegmentKind.BLOCK_MATH,
                        content=body,
                        raw=raw,
                    )
                )
            else:
                _append_prose(segments, raw)
        elif match.group("block_bracket") is not None:
            body = (match.group("block_bracket_body") or "").strip()
            if body:
                segments.append(
                    ContentSegment(
                        kind=SegmentKind.BLOCK_MATH,
                        content=body,
                        raw=raw,
                    )
                )
            else:
                _append_prose(segments, raw)
        elif match.group("inline_math") is not None:
            body = (match.group("inline_math_body") or "").strip()
            if body:
                segments.append(
                    ContentSegment(
                        kind=SegmentKind.INLINE_MATH,
                        content=body,
                        raw=raw,
                    )
                )
            else:
                _append_prose(segments, raw)

        cursor = end

    if cursor < len(normalized):
        _append_prose(segments, normalized[cursor:])

    return segments


def _make_ctk_image(pil_image: Any, size: Tuple[int, int]) -> Optional[Any]:
    """Create a CTkImage if customtkinter is available, otherwise return None."""
    try:
        import customtkinter as ctk

        return ctk.CTkImage(light_image=pil_image, dark_image=pil_image, size=size)
    except Exception:
        return None


class FormulaRenderer:
    """Renders LaTeX expressions to cached high-DPI dark-mode images via matplotlib."""

    def __init__(
        self,
        *,
        dpi: int = 200,
        scale: float = 2.0,
        inline_font_size: float = 13.0,
        block_font_size: float = 16.0,
        text_color: str = COLORS["text_math"],
        max_cache_size: int = 256,
    ) -> None:
        if dpi <= 0:
            raise ValueError("dpi must be positive")
        if scale <= 0:
            raise ValueError("scale must be positive")
        if max_cache_size < 0:
            raise ValueError("max_cache_size must be non-negative")

        self.dpi = dpi
        self._base_dpi = dpi
        self.scale = scale
        self.inline_font_size = inline_font_size
        self._base_inline_font_size = inline_font_size
        self.block_font_size = block_font_size
        self._base_block_font_size = block_font_size
        self._ui_scale = 1.0
        self.text_color = text_color
        self.max_cache_size = max_cache_size

        self._cache: OrderedDict[Tuple[Any, ...], RenderedFormula] = OrderedDict()
        self._cache_hits = 0
        self._cache_misses = 0

    @property
    def cache_size(self) -> int:
        return len(self._cache)

    @property
    def cache_hits(self) -> int:
        return self._cache_hits

    @property
    def cache_misses(self) -> int:
        return self._cache_misses

    @property
    def ui_scale(self) -> float:
        """Return the current UI scale factor applied to formula fonts and DPI."""
        return self._ui_scale

    def set_scale(self, scale: float) -> float:
        """Scale formula font sizes and DPI for the given UI scale factor."""
        clamped = clamp_widget_scale(scale)
        self._ui_scale = clamped
        self.inline_font_size = round(self._base_inline_font_size * clamped, 2)
        self.block_font_size = round(self._base_block_font_size * clamped, 2)
        self.dpi = max(72, int(round(self._base_dpi * clamped)))
        return clamped

    def clear_cache(self) -> None:
        """Evict all cached formula renders and reset hit/miss counters."""
        self._cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0

    @staticmethod
    def is_matplotlib_available() -> bool:
        """Return True if matplotlib.mathtext and PIL.Image can be imported."""
        try:
            from matplotlib import mathtext  # noqa: F401
            from matplotlib.font_manager import FontProperties  # noqa: F401
            from PIL import Image  # noqa: F401

            return True
        except Exception:
            return False

    def segment(self, text: str) -> List[ContentSegment]:
        """Segment text into prose, code blocks, inline math, and block math."""
        return segment_content(text)

    def render(self, latex: str, *, display_mode: bool = False) -> RenderedFormula:
        """Render a LaTeX expression to a cached high-DPI dark-mode image.

        Falls back to plain text when matplotlib/PIL is unavailable or the LaTeX
        expression is malformed.
        """
        cleaned = latex.strip()
        font_size = self.block_font_size if display_mode else self.inline_font_size
        cache_key = (cleaned, display_mode, font_size, self.dpi, self.text_color)

        if cache_key in self._cache:
            self._cache_hits += 1
            self._cache.move_to_end(cache_key)
            return self._cache[cache_key]

        self._cache_misses += 1
        result = self._render_uncached(cleaned, display_mode, font_size)

        if self.max_cache_size > 0:
            self._cache[cache_key] = result
            while len(self._cache) > self.max_cache_size:
                self._cache.popitem(last=False)

        return result

    def render_segments(
        self, text: str
    ) -> List[Tuple[ContentSegment, Optional[RenderedFormula]]]:
        """Segment text and render any math segments."""
        output: List[Tuple[ContentSegment, Optional[RenderedFormula]]] = []
        for seg in self.segment(text):
            if seg.kind == SegmentKind.INLINE_MATH:
                output.append((seg, self.render(seg.content, display_mode=False)))
            elif seg.kind == SegmentKind.BLOCK_MATH:
                output.append((seg, self.render(seg.content, display_mode=True)))
            else:
                output.append((seg, None))
        return output

    def _render_uncached(
        self, cleaned_latex: str, display_mode: bool, font_size: float
    ) -> RenderedFormula:
        fallback = format_fallback(cleaned_latex, display_mode=display_mode)
        if not cleaned_latex:
            return RenderedFormula(
                latex=cleaned_latex,
                display_mode=display_mode,
                fallback_text=fallback,
                error="Empty LaTeX expression",
            )

        try:
            from matplotlib import mathtext
            from matplotlib.font_manager import FontProperties
            from PIL import Image
        except Exception as exc:
            return RenderedFormula(
                latex=cleaned_latex,
                display_mode=display_mode,
                fallback_text=fallback,
                error=f"Rendering dependency unavailable: {exc}",
            )

        buf = io.BytesIO()
        try:
            prop = FontProperties(size=font_size)
            normalized_latex = normalize_latex(cleaned_latex)
            expr = f"${normalized_latex}$"
            mathtext.math_to_image(
                expr,
                buf,
                dpi=self.dpi,
                prop=prop,
                format="png",
                color=self.text_color,
            )
            buf.seek(0)
            pil_img = Image.open(buf)
            pil_img.load()
            if getattr(pil_img, "mode", None) != "RGBA" and hasattr(pil_img, "convert"):
                pil_img = pil_img.convert("RGBA")

            logical_w = max(1, round(pil_img.width / self.scale))
            logical_h = max(1, round(pil_img.height / self.scale))
            ctk_img = _make_ctk_image(pil_img, (logical_w, logical_h))
            return RenderedFormula(
                latex=cleaned_latex,
                display_mode=display_mode,
                pil_image=pil_img,
                ctk_image=ctk_img,
                width=logical_w,
                height=logical_h,
                fallback_text=fallback,
                error=None,
            )
        except Exception as exc:
            return RenderedFormula(
                latex=cleaned_latex,
                display_mode=display_mode,
                fallback_text=fallback,
                error=str(exc),
            )
        finally:
            buf.close()
