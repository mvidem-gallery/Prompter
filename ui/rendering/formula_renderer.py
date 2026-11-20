"""Text segmentation and LaTeX formula rendering for Ecoute's Gemini-style UI."""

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


def format_fallback(latex: str, display_mode: bool = False) -> str:
    """Format a LaTeX expression for readable plain-text fallback."""
    cleaned = latex.strip()
    if display_mode:
        return f"$$ {cleaned} $$"
    return f"${cleaned}$"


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
            expr = f"${cleaned_latex}$"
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
