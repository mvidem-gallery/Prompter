"""End-to-end smoke tests for the Gemini AI chat & LaTeX formula pipeline.

Covers:
    User chat input -> transcript context -> mocked GeminiResponder stream
    with inline/block LaTeX formulas & code blocks -> FormulaRenderer & ChatPane
    -> SessionStore & exporter (Markdown/JSON) -> PrompterApp UI controller.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import MagicMock, patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.gemini import GeminiResponder
from backend.session.store import SessionStore
from ui.rendering.formula_renderer import SegmentKind


def _build_fake_ctk_module() -> types.ModuleType:
    """Create a headless fake customtkinter module for E2E UI controller tests."""
    fake = types.ModuleType("customtkinter")

    class _Var:
        def __init__(self, value=None):
            self._value = value

        def get(self):
            return self._value

        def set(self, value):
            self._value = value

    class _Widget:
        def __init__(self, master=None, **kwargs):
            self.master = master
            self.config = dict(kwargs)
            self.visible = True
            self.destroyed = False
            self._bindings: dict[str, object] = {}

        def grid(self, *args, **kwargs):
            self.visible = True

        def grid_remove(self):
            self.visible = False

        def grid_forget(self):
            self.visible = False

        def pack(self, *args, **kwargs):
            self.visible = True

        def pack_forget(self):
            self.visible = False

        def grid_columnconfigure(self, *args, **kwargs):
            pass

        def grid_rowconfigure(self, *args, **kwargs):
            pass

        def configure(self, **kwargs):
            self.config.update(kwargs)

        def cget(self, key):
            return self.config.get(key, "#1F538D")

        def bind(self, sequence, callback=None, add=None):
            self._bindings[sequence] = callback

        def destroy(self):
            self.destroyed = True

    class _Root(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self.clipboard = ""
            self.protocols = {}
            self._after_seq = 0
            self.after_calls = []

        def title(self, _text):
            pass

        def geometry(self, _geo):
            pass

        def minsize(self, _w, _h):
            pass

        def protocol(self, name, cb):
            self.protocols[name] = cb

        def after(self, ms, cb):
            self._after_seq += 1
            self.after_calls.append((self._after_seq, ms, cb))
            return self._after_seq

        def after_cancel(self, _after_id):
            pass

        def clipboard_clear(self):
            self.clipboard = ""

        def clipboard_append(self, text):
            self.clipboard += text

        def mainloop(self):
            pass

    class _Textbox(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._content = ""
            self.tags = {}

        def delete(self, _start, _end):
            self._content = ""

        def insert(self, index, text, tag=None):
            if index == "0.0":
                self._content = text + self._content
            else:
                self._content += text

        def get(self, _start, _end):
            return self._content

        def tag_config(self, tag_name, **kwargs):
            self.tags[tag_name] = kwargs

        def see(self, _index):
            pass

    class _Entry(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._value = ""

        def get(self):
            return self._value

        def delete(self, _start, _end):
            self._value = ""

        def insert(self, _index, text):
            self._value += text

    class _Slider(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._value = 0

        def set(self, value):
            self._value = value

        def get(self):
            return self._value

    class _OptionMenu(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._variable = kwargs.get("variable")
            values = kwargs.get("values") or []
            self._value = values[0] if values else ""

        def set(self, value):
            self._value = value
            if self._variable is not None:
                self._variable.set(value)

        def get(self):
            if self._variable is not None:
                return self._variable.get()
            return self._value

    class _Toplevel(_Root):
        def resizable(self, _w, _h):
            pass

        def transient(self, _master):
            pass

        def grab_set(self):
            pass

        def focus_set(self):
            pass

    fake.set_appearance_mode = lambda _mode: None
    fake.set_default_color_theme = lambda _theme: None
    fake.CTk = _Root
    fake.CTkBaseClass = _Widget
    fake.CTkFrame = _Widget
    fake.CTkScrollableFrame = _Widget
    fake.CTkLabel = _Widget
    fake.CTkButton = _Widget
    fake.CTkCheckBox = _Widget
    fake.CTkSwitch = _Widget
    fake.CTkEntry = _Entry
    fake.CTkOptionMenu = _OptionMenu
    fake.CTkSlider = _Slider
    fake.CTkTextbox = _Textbox
    fake.CTkToplevel = _Toplevel
    fake.CTkImage = lambda light_image=None, dark_image=None, size=None: types.SimpleNamespace(
        light_image=light_image, dark_image=dark_image, size=size
    )
    fake.BooleanVar = _Var
    fake.StringVar = _Var
    fake.IntVar = _Var
    return fake


def _build_fake_genai_types() -> types.SimpleNamespace:
    """Create minimal google.genai.types stand-in for GeminiResponder."""

    class _ThinkingLevel:
        MINIMAL = "MINIMAL"
        LOW = "LOW"

    class _ThinkingConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class _GenerateContentConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    return types.SimpleNamespace(
        ThinkingLevel=_ThinkingLevel,
        ThinkingConfig=_ThinkingConfig,
        GenerateContentConfig=_GenerateContentConfig,
    )


class ChatFormulaPipelineE2ETests(unittest.TestCase):
    """End-to-end smoke tests for AI chat, transcript context, formulas, and export."""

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
        bus = EventBus()
        log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
        store = SessionStore(event_bus=bus)
        cfg = AppConfig(
            sessions_dir=str(Path(tmp_dir) / "sessions"),
            include_transcript_context=True,
        )
        root = self._fake_ctk.CTk()
        app = self.app_mod.PrompterApp(
            root=root,
            config=cfg,
            config_path=Path(tmp_dir) / "config.json",
            event_bus=bus,
            log_manager=log_mgr,
            session_store=store,
            auto_start=False,
        )
        return app, bus, log_mgr, store

    @staticmethod
    def _wait_for_chat_idle(app, timeout: float = 3.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            app.process_pending_events()
            if not app._chat_streaming:
                return
            time.sleep(0.01)
        app.process_pending_events()

    def test_chat_input_with_transcript_context_latex_stream_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, bus, log_mgr, store = self._create_app(tmp)

            # 1. Simulate live transcript arriving via EventBus -> SessionStore & TranscriptPane
            transcript_text = "Співрозмовник: [Поясніть формулу енергії та гаусів інтеграл.]"
            bus.publish(
                TOPIC_TRANSCRIPT,
                {
                    "transcript": transcript_text,
                    "entries": [
                        {
                            "speaker": "Співрозмовник",
                            "text": "Поясніть формулу енергії та гаусів інтеграл.",
                        }
                    ],
                },
            )
            app.process_pending_events()
            self.assertIn("гаусів інтеграл", app.transcript_pane.get_text())

            # 2. Configure mocked GeminiResponder streaming prose + inline/block LaTeX + code
            mock_client = MagicMock()
            stream_chunks = [
                types.SimpleNamespace(text="Енергія спокою: $E = mc^2$.\n\n"),
                types.SimpleNamespace(
                    text="$$\n\\int_0^\\infty e^{-x^2}\\,dx = \\frac{\\sqrt{\\pi}}{2}\n$$\n\n"
                ),
                types.SimpleNamespace(
                    text="```python\nimport math\nprint(math.sqrt(math.pi) / 2)\n```"
                ),
            ]
            mock_client.models.generate_content_stream.return_value = iter(stream_chunks)
            app.responder = GeminiResponder(
                client=mock_client,
                types_module=_build_fake_genai_types(),
                models=("gemini-3.5-flash-lite",),
                log_manager=log_mgr,
            )

            # 3. Submit user chat prompt through PrompterApp controller
            submitted = app.send_chat_message("Поясни детально з формулами")
            self.assertTrue(submitted)
            self._wait_for_chat_idle(app)

            self.assertFalse(app._chat_streaming)
            mock_client.models.generate_content_stream.assert_called_once()
            call_kwargs = mock_client.models.generate_content_stream.call_args.kwargs
            sent_contents = call_kwargs["contents"]
            self.assertEqual(len(sent_contents), 1)
            self.assertIn("Поясніть формулу енергії та гаусів інтеграл.", sent_contents[0]["parts"][0]["text"])
            self.assertIn("Поясни детально з формулами", sent_contents[0]["parts"][0]["text"])

            # 4. Verify ChatPane messages (unified voice + user + assistant) & FormulaRenderer caching
            pane_messages = app.chat_pane.get_messages()
            self.assertEqual(len(pane_messages), 3)
            self.assertEqual(pane_messages[0].role, "voice")
            self.assertEqual(pane_messages[1].role, "user")
            self.assertEqual(pane_messages[2].role, "assistant")
            self.assertFalse(pane_messages[2].is_streaming)
            self.assertIn("E = mc^2", pane_messages[2].content)

            segments = app.chat_pane.formula_renderer.segment(pane_messages[2].content)
            kinds = {seg.kind for seg in segments}
            self.assertIn(SegmentKind.PROSE, kinds)
            self.assertIn(SegmentKind.INLINE_MATH, kinds)
            self.assertIn(SegmentKind.BLOCK_MATH, kinds)
            self.assertIn(SegmentKind.CODE_BLOCK, kinds)
            self.assertGreaterEqual(app.chat_pane.formula_renderer.cache_size, 2)

            # 5. Verify SessionStore persistence and Markdown/JSON export
            snap = store.snapshot()
            self.assertEqual(len(snap.chat_messages), 2)
            self.assertEqual(snap.chat_messages[0].role, "user")
            self.assertEqual(snap.chat_messages[1].role, "assistant")
            self.assertEqual(snap.chat_messages[1].model_name, "gemini-3.5-flash-lite")

            md_path = app.export_session_to_file(Path(tmp) / "session_chat.md", fmt="md")
            md_content = md_path.read_text(encoding="utf-8")
            self.assertIn("## AI Чат", md_content)
            self.assertIn("Поясни детально з формулами", md_content)
            self.assertIn("E = mc^2", md_content)

            json_path = app.export_session_to_file(Path(tmp) / "session_chat.json", fmt="json")
            exported_json = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(exported_json["chat_messages"]), 2)
            self.assertEqual(len(exported_json["transcripts"]), 1)

    def test_multi_turn_history_context_toggle_and_new_chat(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _bus, log_mgr, store = self._create_app(tmp)
            store.add_transcript("Співрозмовник", "Теорема Піфагора.")

            mock_client = MagicMock()
            mock_client.models.generate_content_stream.side_effect = [
                iter([types.SimpleNamespace(text="Перша відповідь: $a^2 + b^2 = c^2$.")]),
                iter([types.SimpleNamespace(text="Друга відповідь без контексту транскрипту.")]),
            ]
            app.responder = GeminiResponder(
                client=mock_client,
                types_module=_build_fake_genai_types(),
                models=("gemini-3.5-flash-lite",),
                log_manager=log_mgr,
            )

            self.assertTrue(app.send_chat_message("Перше питання"))
            self._wait_for_chat_idle(app)

            # Turn off transcript context and send a second turn
            app.chat_composer.set_context_enabled(False)
            app.on_chat_context_toggle(False)
            self.assertFalse(app.config.include_transcript_context)

            self.assertTrue(app.send_chat_message("Друге питання"))
            self._wait_for_chat_idle(app)

            second_call_contents = mock_client.models.generate_content_stream.call_args_list[1].kwargs["contents"]
            # History (2 previous messages) + current user turn = 3 contents entries
            self.assertEqual(len(second_call_contents), 3)
            self.assertEqual(second_call_contents[0]["role"], "user")
            self.assertEqual(second_call_contents[1]["role"], "model")
            self.assertNotIn("Теорема Піфагора.", second_call_contents[2]["parts"][0]["text"])

            # Clear chat and verify transcript stays intact
            app.new_chat()
            app.process_pending_events()
            self.assertEqual(len(app.chat_pane.get_messages()), 0)
            self.assertEqual(len(store.snapshot().chat_messages), 0)
            self.assertEqual(len(store.snapshot().transcripts), 1)


if __name__ == "__main__":
    unittest.main()
