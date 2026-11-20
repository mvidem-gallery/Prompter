"""Unit tests for ui.components.splitter (SplitterHandle and drag math)."""

import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


class _DummyFrame:
    def __init__(self, master=None, **kwargs):
        self.master = master
        self.kwargs = dict(kwargs)
        self.bindings = {}

    def configure(self, **kwargs):
        self.kwargs.update(kwargs)

    def bind(self, sequence, callback):
        self.bindings[sequence] = callback


def _import_splitter():
    fake_ctk = types.SimpleNamespace(CTkFrame=_DummyFrame, CTkBaseClass=object)
    splitter_path = Path(__file__).resolve().parents[2] / "src" / "ui" / "components" / "splitter.py"
    with patch.dict(sys.modules, {"customtkinter": fake_ctk}):
        spec = importlib.util.spec_from_file_location("_isolated_splitter", splitter_path)
        module = importlib.util.module_from_spec(spec)
        assert spec is not None and spec.loader is not None
        spec.loader.exec_module(module)
        return module


class SplitterMathTests(unittest.TestCase):
    def test_compute_horizontal_ratio_clamps_and_scales(self):
        splitter = _import_splitter()
        self.assertAlmostEqual(
            splitter.compute_horizontal_ratio(0.38, 120, 1000, min_ratio=0.15, max_ratio=0.75),
            0.50,
        )
        self.assertAlmostEqual(
            splitter.compute_horizontal_ratio(0.38, -500, 1000, min_ratio=0.15, max_ratio=0.75),
            0.15,
        )
        self.assertAlmostEqual(
            splitter.compute_horizontal_ratio(0.38, 600, 1000, min_ratio=0.15, max_ratio=0.75),
            0.75,
        )
        # Zero/negative width safely returns clamped start_ratio
        self.assertAlmostEqual(splitter.compute_horizontal_ratio(0.90, 50, 0), 0.75)

    def test_compute_vertical_size_normal_and_inverted_clamping(self):
        splitter = _import_splitter()
        self.assertEqual(
            splitter.compute_vertical_size(120.0, 40, min_size=60.0, max_size=360.0, invert=False),
            160.0,
        )
        # Inverted: dragging down (+30px) shrinks bottom pane
        self.assertEqual(
            splitter.compute_vertical_size(120.0, 30, min_size=60.0, max_size=360.0, invert=True),
            90.0,
        )
        # Inverted: dragging up (-100px) grows bottom pane, clamped at max_size
        self.assertEqual(
            splitter.compute_vertical_size(300.0, -100, min_size=60.0, max_size=360.0, invert=True),
            360.0,
        )
        self.assertEqual(
            splitter.compute_vertical_size(80.0, 100, min_size=60.0, max_size=360.0, invert=True),
            60.0,
        )


class SplitterHandleTests(unittest.TestCase):
    def test_cursors_and_drag_callbacks(self):
        splitter = _import_splitter()
        events = []

        h_splitter = splitter.SplitterHandle(
            None,
            orientation="horizontal",
            on_drag_start=lambda: events.append(("start", 0)),
            on_drag=lambda d: events.append(("drag", d)),
            on_drag_end=lambda: events.append(("end", 0)),
        )
        v_splitter = splitter.SplitterHandle(None, orientation="vertical")

        self.assertEqual(h_splitter.kwargs["cursor"], "sb_h_double_arrow")
        self.assertEqual(v_splitter.kwargs["cursor"], "sb_v_double_arrow")

        with self.assertRaises(ValueError):
            splitter.SplitterHandle(None, orientation="diagonal")

        # Simulate press -> motion -> release on horizontal splitter
        h_splitter.bindings["<ButtonPress-1>"](types.SimpleNamespace(x_root=200, y_root=100))
        h_splitter.bindings["<B1-Motion>"](types.SimpleNamespace(x_root=245, y_root=120))
        h_splitter.bindings["<ButtonRelease-1>"](types.SimpleNamespace(x_root=245, y_root=120))

        self.assertEqual(events, [("start", 0), ("drag", 45), ("end", 0)])


if __name__ == "__main__":
    unittest.main()
