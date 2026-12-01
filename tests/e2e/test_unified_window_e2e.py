"""End-to-end smoke tests for unified single-window chat, Gemini model switching, and per-widget scaling.

Covers:
    1. Unified voice + live AI hint + typed chat flow in ChatPane & collapsible TranscriptPane.
    2. Expanded Gemini model catalog, runtime model switching, and AppConfig persistence.
    3. Per-widget scaling controls (WidgetScalePopover), clamping, reset, and AppConfig persistence.
"""

from __future__ import annotations

import importlib
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.config import (
    AVAILABLE_GEMINI_MODELS,
    AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
    AppConfig,
    DEFAULT_LAYOUT_RATIOS,
    LAYOUT_RATIO_BOUNDS,
    WIDGET_SCALE_MIN,
)
from backend.core.events import EventBus, TOPIC_RESPONSE, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.gemini import GeminiResponder
from backend.session.store import SessionStore
from tests.e2e.test_chat_formula_e2e import _build_fake_ctk_module, _build_fake_genai_types
from ui.rendering.formula_renderer import FormulaRenderer, format_fallback, normalize_latex


class UnifiedWindowE2ETests(unittest.TestCase):
    """E2E tests for unified window, expanded Gemini models, and widget scaling."""

    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_fake_ctk_module()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
        cls.components = importlib.import_module("ui.components")
        cls.app_mod = importlib.import_module("ui.app")

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if (
                mod_name in ("ui.app", "ui.components")
                or mod_name.startswith("ui.components.")
            ):
                sys.modules.pop(mod_name, None)
        cls._patcher.stop()

    def _create_app(self, tmp_dir: str):
        cfg_path = Path(tmp_dir) / "config.json"
        bus = EventBus()
        log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
        store = SessionStore(event_bus=bus)
        cfg = AppConfig(
            sessions_dir=str(Path(tmp_dir) / "sessions"),
            include_transcript_context=True,
        )
        cfg.save(cfg_path)
        root = self._fake_ctk.CTk()
        app = self.app_mod.PrompterApp(
            root=root,
            config=cfg,
            config_path=cfg_path,
            event_bus=bus,
            log_manager=log_mgr,
            session_store=store,
            auto_start=False,
        )
        return app, bus, log_mgr, store, cfg_path

    @staticmethod
    def _wait_for_chat_idle(app, timeout: float = 3.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            app.process_pending_events()
            if not app._chat_streaming:
                return
            time.sleep(0.01)
        app.process_pending_events()

    def test_unified_voice_live_hint_and_typed_chat_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, bus, log_mgr, _store, _cfg_path = self._create_app(tmp)
            try:
                self.assertFalse(hasattr(app, "response_pane"))
                self.assertTrue(app.transcript_visible)

                # 1. Voice transcript arrives -> appears in TranscriptPane AND unified ChatPane
                bus.publish(
                    TOPIC_TRANSCRIPT,
                    {
                        "transcript": "Співрозмовник: [Що таке asyncio?]",
                        "entries": [
                            {
                                "speaker": "Співрозмовник",
                                "text": "Що таке asyncio?",
                            }
                        ],
                    },
                )
                # 2. Live AI hint streams via TOPIC_RESPONSE into the same ChatPane
                bus.publish(
                    TOPIC_RESPONSE,
                    {
                        "text": "asyncio — це бібліотека для ",
                        "is_final": False,
                        "model": "gemini-3.5-flash-lite",
                    },
                )
                bus.publish(
                    TOPIC_RESPONSE,
                    {
                        "text": "asyncio — це бібліотека для асинхронного I/O в Python.",
                        "is_final": True,
                        "model": "gemini-3.5-flash-lite",
                    },
                )
                app.process_pending_events()

                # 3. Typed chat prompt also renders into the same ChatPane
                mock_client = MagicMock()
                mock_client.models.generate_content_stream.return_value = iter(
                    [types.SimpleNamespace(text="Event loop керує корутинами.")]
                )
                app.responder = GeminiResponder(
                    client=mock_client,
                    types_module=_build_fake_genai_types(),
                    models=AVAILABLE_GEMINI_MODELS,
                    log_manager=log_mgr,
                )
                self.assertTrue(app.send_chat_message("Наведи приклад event loop"))
                self._wait_for_chat_idle(app)

                messages = app.chat_pane.get_messages()
                roles = [m.role for m in messages]
                self.assertEqual(roles, ["voice", "assistant", "user", "assistant"])
                self.assertIn("Що таке asyncio?", messages[0].content)
                self.assertIn("асинхронного I/O", messages[1].content)
                self.assertIn("Наведи приклад event loop", messages[2].content)
                self.assertIn("Event loop керує корутинами.", messages[3].content)

                # 4. Collapsible TranscriptPane toggle
                self.assertFalse(app.toggle_transcript_pane())
                self.assertFalse(app.transcript_visible)
                self.assertTrue(app.toggle_transcript_pane())
                self.assertTrue(app.transcript_visible)
            finally:
                app.on_close()

    def test_expanded_gemini_model_catalog_and_runtime_switching(self):
        self.assertIn("gemini-2.5-pro", AVAILABLE_GEMINI_MODELS)
        self.assertIn("gemini-3.5-flash-lite", AVAILABLE_GEMINI_MODELS)
        self.assertIn("gemini-4-hydrogen", AVAILABLE_GEMINI_MODELS)
        self.assertIn("gemini-2.5-flash", AVAILABLE_GEMINI_TRANSCRIBER_MODELS)

        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, log_mgr, _store, cfg_path = self._create_app(tmp)
            try:
                mock_client = MagicMock()
                mock_client.models.generate_content_stream.return_value = iter(
                    [types.SimpleNamespace(text="Відповідь від Gemini 4 Hydrogen.")]
                )
                app.responder = GeminiResponder(
                    client=mock_client,
                    types_module=_build_fake_genai_types(),
                    models=AVAILABLE_GEMINI_MODELS,
                    log_manager=log_mgr,
                )

                selected = app.set_active_model("gemini-4-hydrogen", persist=True)
                self.assertEqual(selected, "gemini-4-hydrogen")
                self.assertEqual(app.config.active_responder_model, "gemini-4-hydrogen")
                self.assertEqual(app.responder.active_model, "gemini-4-hydrogen")
                self.assertEqual(app.command_bar.ai_model_var.get(), "gemini-4-hydrogen")

                reloaded = AppConfig.load(cfg_path)
                self.assertEqual(reloaded.active_responder_model, "gemini-4-hydrogen")

                self.assertTrue(app.send_chat_message("Перевір активну модель"))
                self._wait_for_chat_idle(app)

                call_kwargs = mock_client.models.generate_content_stream.call_args.kwargs
                self.assertEqual(call_kwargs["model"], "gemini-4-hydrogen")
            finally:
                app.on_close()

    def test_per_widget_scaling_popover_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, _log_mgr, _store, cfg_path = self._create_app(tmp)
            try:
                applied_chat = app.set_widget_scale("chat", 1.35, persist=True)
                applied_header = app.set_widget_scale("header", 0.50, persist=True)

                self.assertAlmostEqual(applied_chat, 1.35)
                self.assertAlmostEqual(applied_header, WIDGET_SCALE_MIN)
                self.assertAlmostEqual(app.chat_pane.scale, 1.35)
                self.assertAlmostEqual(app.command_bar.scale, WIDGET_SCALE_MIN)

                reloaded = AppConfig.load(cfg_path)
                self.assertAlmostEqual(reloaded.widget_scales["chat"], 1.35)
                self.assertAlmostEqual(reloaded.widget_scales["header"], WIDGET_SCALE_MIN)

                popover = app.open_scale_popover()
                self.assertIsNotNone(popover)
                self.assertFalse(getattr(popover, "destroyed", False))

                reset_scales = app.reset_widget_scales(persist=True)
                self.assertEqual(
                    set(reset_scales.keys()),
                    {"header", "toolbar", "transcript", "chat", "composer", "logs"},
                )
                for val in reset_scales.values():
                    self.assertAlmostEqual(val, 1.0)

                reloaded_after_reset = AppConfig.load(cfg_path)
                for val in reloaded_after_reset.widget_scales.values():
                    self.assertAlmostEqual(val, 1.0)
            finally:
                app.on_close()

    def test_human_readable_text_formula_normalization_and_fallback(self):
        raw_latex = r"\text{Accuracy} = \frac{TP + TN}{\text{Total}}"
        normalized = normalize_latex(raw_latex)
        self.assertIn(r"\mathrm{Accuracy}", normalized)
        self.assertIn(r"\mathrm{Total}", normalized)
        self.assertNotIn(r"\text{", normalized)

        fallback = format_fallback(raw_latex)
        self.assertIn("Accuracy", fallback)
        self.assertIn("Total", fallback)
        self.assertNotIn(r"\text", fallback)
        self.assertNotIn(r"\frac", fallback)

        # Force fallback path (matplotlib unavailable) to verify human-readable fallback
        fallback_renderer = FormulaRenderer()
        with patch.object(FormulaRenderer, "is_matplotlib_available", return_value=False):
            rendered_fb = fallback_renderer.render(raw_latex)
        self.assertFalse(rendered_fb.is_rendered)
        self.assertNotIn(r"\text", rendered_fb.fallback_text)
        self.assertIn("Accuracy", rendered_fb.fallback_text)

        # End-to-end chat flow with \text{...} formula through PrompterApp -> ChatPane
        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, log_mgr, _store, _cfg_path = self._create_app(tmp)
            try:
                mock_client = MagicMock()
                mock_client.models.generate_content_stream.return_value = iter(
                    [types.SimpleNamespace(text=f"Формула точності: $${raw_latex}$$")]
                )
                app.responder = GeminiResponder(
                    client=mock_client,
                    types_module=_build_fake_genai_types(),
                    models=AVAILABLE_GEMINI_MODELS,
                    log_manager=log_mgr,
                )
                self.assertTrue(app.send_chat_message("Покажи формулу Accuracy"))
                self._wait_for_chat_idle(app)

                messages = app.chat_pane.get_messages()
                self.assertEqual(len(messages), 2)
                self.assertIn(r"\text{Accuracy}", messages[1].content)
            finally:
                app.on_close()

    def test_drag_splitters_and_layout_ratios_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, _log_mgr, _store, cfg_path = self._create_app(tmp)
            try:
                # Verify splitter orientations and resize cursors
                self.assertEqual(app.workspace_splitter.orientation, "horizontal")
                self.assertEqual(app.workspace_splitter.cget("cursor"), "sb_h_double_arrow")
                self.assertEqual(app.composer_splitter.orientation, "vertical")
                self.assertEqual(app.composer_splitter.cget("cursor"), "sb_v_double_arrow")
                self.assertEqual(app.log_splitter.orientation, "vertical")
                self.assertEqual(app.log_splitter.cget("cursor"), "sb_v_double_arrow")

                # 1. Drag horizontal workspace splitter right by +120px (default fake width=1000 -> +0.12)
                start_ratio = app.config.layout_ratios["transcript_ratio"]
                self.assertAlmostEqual(start_ratio, DEFAULT_LAYOUT_RATIOS["transcript_ratio"])
                app.workspace_splitter._handle_press(types.SimpleNamespace(x_root=500, y_root=200))
                app.workspace_splitter._handle_motion(types.SimpleNamespace(x_root=620, y_root=200))
                app.workspace_splitter._handle_release(types.SimpleNamespace(x_root=620, y_root=200))
                min_r, max_r = LAYOUT_RATIO_BOUNDS["transcript_ratio"]
                self.assertGreater(app.config.layout_ratios["transcript_ratio"], start_ratio)
                self.assertGreaterEqual(app.config.layout_ratios["transcript_ratio"], min_r)
                self.assertLessEqual(app.config.layout_ratios["transcript_ratio"], max_r)

                # 2. Drag vertical composer splitter up by 40px (delta=-40 -> invert=True -> +40px height)
                start_comp_h = app.config.layout_ratios["composer_height"]
                app.composer_splitter._handle_press(types.SimpleNamespace(x_root=500, y_root=400))
                app.composer_splitter._handle_motion(types.SimpleNamespace(x_root=500, y_root=360))
                app.composer_splitter._handle_release(types.SimpleNamespace(x_root=500, y_root=360))
                self.assertAlmostEqual(
                    app.config.layout_ratios["composer_height"],
                    start_comp_h + 40.0,
                )

                # 3. Show logs and drag log splitter up by 50px (delta=-50 -> +50px height)
                app.toggle_logs()
                start_log_h = app.config.layout_ratios["log_height"]
                app.log_splitter._handle_press(types.SimpleNamespace(x_root=500, y_root=600))
                app.log_splitter._handle_motion(types.SimpleNamespace(x_root=500, y_root=550))
                app.log_splitter._handle_release(types.SimpleNamespace(x_root=500, y_root=550))
                self.assertAlmostEqual(
                    app.config.layout_ratios["log_height"],
                    start_log_h + 50.0,
                )

                # Verify persisted layout_ratios reload cleanly from disk
                reloaded = AppConfig.load(cfg_path)
                self.assertAlmostEqual(
                    reloaded.layout_ratios["transcript_ratio"],
                    app.config.layout_ratios["transcript_ratio"],
                )
                self.assertAlmostEqual(
                    reloaded.layout_ratios["composer_height"],
                    app.config.layout_ratios["composer_height"],
                )
                self.assertAlmostEqual(
                    reloaded.layout_ratios["log_height"],
                    app.config.layout_ratios["log_height"],
                )
            finally:
                app.on_close()

    def test_log_drawer_hidden_by_default_and_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, _log_mgr, _store, _cfg_path = self._create_app(tmp)
            try:
                self.assertFalse(app.log_drawer.is_visible)
                self.assertFalse(app.log_drawer.visible)
                self.assertFalse(app.log_splitter.visible)

                app.toggle_logs()
                self.assertTrue(app.log_drawer.is_visible)
                self.assertTrue(app.log_drawer.visible)
                self.assertTrue(app.log_splitter.visible)

                app.toggle_logs()
                self.assertFalse(app.log_drawer.is_visible)
                self.assertFalse(app.log_drawer.visible)
                self.assertFalse(app.log_splitter.visible)
            finally:
                app.on_close()


if __name__ == "__main__":
    unittest.main()
