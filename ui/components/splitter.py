"""Draggable splitter handle component and layout drag math helpers."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui.theme import COLORS


def compute_horizontal_ratio(
    start_ratio: float,
    delta_px: int,
    total_width: int,
    *,
    min_ratio: float = 0.15,
    max_ratio: float = 0.75,
) -> float:
    """Compute a clamped horizontal split ratio after a pointer drag of ``delta_px``."""
    if total_width <= 0:
        return max(min_ratio, min(max_ratio, float(start_ratio)))
    updated = float(start_ratio) + (float(delta_px) / float(total_width))
    return max(min_ratio, min(max_ratio, updated))


def compute_vertical_size(
    start_size: float,
    delta_px: int,
    *,
    min_size: float,
    max_size: float,
    invert: bool = False,
) -> float:
    """Compute a clamped vertical pane size after a pointer drag of ``delta_px``.

    When ``invert`` is True (for a splitter sitting *above* the target pane),
    dragging downward (positive ``delta_px``) shrinks the pane.
    """
    signed_delta = -float(delta_px) if invert else float(delta_px)
    updated = float(start_size) + signed_delta
    return max(float(min_size), min(float(max_size), updated))


class SplitterHandle(ctk.CTkFrame):
    """Thin draggable divider with resize cursor and hover feedback."""

    CURSORS = {
        "horizontal": "sb_h_double_arrow",
        "vertical": "sb_v_double_arrow",
    }

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        *,
        orientation: str = "horizontal",
        thickness: int = 6,
        on_drag_start: Callable[[], None] | None = None,
        on_drag: Callable[[int], None] | None = None,
        on_drag_end: Callable[[], None] | None = None,
        fg_color: str | None = None,
        hover_color: str | None = None,
        **kwargs,
    ) -> None:
        if orientation not in self.CURSORS:
            raise ValueError(f"Unsupported splitter orientation: {orientation!r}")

        self.orientation = orientation
        self.thickness = max(2, int(thickness))
        self._on_drag_start = on_drag_start
        self._on_drag = on_drag
        self._on_drag_end = on_drag_end
        self._base_color = fg_color or COLORS["border_subtle"]
        self._hover_color = hover_color or COLORS["border_focus"]
        self._dragging = False
        self._drag_origin = 0

        if orientation == "horizontal":
            kwargs.setdefault("width", self.thickness)
        else:
            kwargs.setdefault("height", self.thickness)

        kwargs.setdefault("fg_color", self._base_color)
        kwargs.setdefault("corner_radius", 2)
        kwargs.setdefault("cursor", self.CURSORS[orientation])
        super().__init__(master, **kwargs)

        if hasattr(self, "bind"):
            self.bind("<Enter>", self._handle_enter)
            self.bind("<Leave>", self._handle_leave)
            self.bind("<ButtonPress-1>", self._handle_press)
            self.bind("<B1-Motion>", self._handle_motion)
            self.bind("<ButtonRelease-1>", self._handle_release)

    def _pointer_coord(self, event) -> int:
        return int(event.x_root if self.orientation == "horizontal" else event.y_root)

    def _handle_enter(self, _event=None) -> None:
        self.configure(fg_color=self._hover_color)

    def _handle_leave(self, _event=None) -> None:
        if not self._dragging:
            self.configure(fg_color=self._base_color)

    def _handle_press(self, event) -> None:
        self._dragging = True
        self._drag_origin = self._pointer_coord(event)
        self.configure(fg_color=self._hover_color)
        if self._on_drag_start is not None:
            self._on_drag_start()

    def _handle_motion(self, event) -> None:
        if not self._dragging:
            return
        delta = self._pointer_coord(event) - self._drag_origin
        if self._on_drag is not None:
            self._on_drag(delta)

    def _handle_release(self, _event=None) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self.configure(fg_color=self._base_color)
        if self._on_drag_end is not None:
            self._on_drag_end()
