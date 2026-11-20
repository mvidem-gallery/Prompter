"""Controller and integration tests for ui.app.PrompterApp and main.py."""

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
from backend.core.events import EventBus, TOPIC_RESPONSE, TOPIC_STATUS, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.base import StreamChunk
from backend.session.store import SessionStore


def _build_fake_ctk_module() -> types.ModuleType:
    """Create a headless fake customtkinter module supporting CTk root and widgets."""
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

        def grid(self, *args, **kwargs):
            self.visible = True

        def grid_remove(self):
            self.visible = False

        def pack(self, *args, **kwargs):
            pass

        def grid_columnconfigure(self, *args, **kwargs):
            pass

        def grid_rowconfigure(self, *args, **kwargs):
            pass

        def configure(self, **kwargs):
            self.config.update(kwargs)

        def cget(self, key):
            return self.config.get(key, "#1F538D")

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

    class _Slider(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._value = 0

        def set(self, value):
            self._value = value

        def get(self):
            return self._value

    class _Toplevel(_Root):
        def resizable(self, _w, _h):
            pass

        def transient(self, _master):
            pass

        def grab_set(self):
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
    fake.CTkEntry = _Widget
    fake.CTkOptionMenu = _Widget
    fake.CTkSlider = _Slider
    fake.CTkTextbox = _Textbox
    fake.CTkToplevel = _Toplevel
    fake.BooleanVar = _Var
    fake.StringVar = _Var
    fake.IntVar = _Var
    return fake


class AppControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_fake_ctk_module()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
        cls.components = importlib.import_module("ui.components")
        cls.app_mod = importlib.import_module("ui.app")
        cls.main_mod = importlib.import_module("main")

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if (
                mod_name in ("ui.app", "main", "ui.components")
                or mod_name.startswith("ui.components.")
            ):
                sys.modules.pop(mod_name, None)
        cls._patcher.stop()

    def _create_app(self, tmp_dir: str, config: AppConfig | None = None):
        bus = EventBus()
        log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
        store = SessionStore(event_bus=bus)
        cfg = config or AppConfig(sessions_dir=str(Path(tmp_dir) / "sessions"))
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
        return app, bus, log_mgr, store, root

    def test_event_bus_drives_streaming_response_transcript_status_and_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, bus, log_mgr, store, _ = self._create_app(tmp)

            log_mgr.set_status("audio", "Слухає (48 кГц)", "ok")
            bus.publish(
                TOPIC_TRANSCRIPT,
                {
                    "transcript": "Співрозмовник: [Розкажіть про GIL у Python]",
                    "entries": [
                        {"speaker": "Співрозмовник", "text": "Розкажіть про GIL у Python"}
                    ],
                },
            )
            bus.publish(
                TOPIC_RESPONSE,
                {
                    "text": "GIL — це...",
                    "model_name": "gemini-3.5-flash-lite",
                    "ttft_seconds": 0.4,
                    "is_final": False,
                },
            )
            app.process_pending_events()

            self.assertFalse(hasattr(app, "response_pane"))
            self.assertIn("Розкажіть про GIL", app.transcript_pane.get_text())
            messages = app.chat_pane.get_messages()
            self.assertEqual(len(messages), 2)
            self.assertEqual(messages[0].role, "voice")
            self.assertEqual(messages[0].speaker, "Співрозмовник")
            self.assertIn("Розкажіть про GIL", messages[0].content)
            self.assertEqual(messages[1].role, "assistant")
            self.assertEqual(messages[1].content, "GIL — це...")
            self.assertTrue(messages[1].is_streaming)
            self.assertEqual(len(store.snapshot().responses), 0)

            bus.publish(
                TOPIC_RESPONSE,
                {
                    "text": "GIL — це глобальний замок інтерпретатора.",
                    "model_name": "gemini-3.5-flash-lite",
                    "ttft_seconds": 0.4,
                    "elapsed_seconds": 1.1,
                    "is_final": True,
                },
            )
            app.process_pending_events()

            self.assertEqual(
                app.chat_pane.get_last_assistant_text(),
                "GIL — це глобальний замок інтерпретатора.",
            )
            self.assertFalse(app.chat_pane.get_messages()[1].is_streaming)
            snap = store.snapshot()
            self.assertEqual(len(snap.transcripts), 1)
            self.assertEqual(len(snap.responses), 1)
            self.assertEqual(snap.responses[0].model_name, "gemini-3.5-flash-lite")
            self.assertGreaterEqual(app.log_drawer.total_count, 1)

            app.on_close()

    def test_apply_settings_persists_config_and_updates_responder(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)
            mock_responder = MagicMock()
            app.responder = mock_responder

            new_settings = self.components.SettingsData(
                stt_mode="gemini",
                whisper_model="medium",
                gemini_model="gemini-2.5-pro",
                audio_device="[3] Speakers (Loopback)",
                language="en",
                auto_respond=False,
                response_interval=3,
                system_prompt="Custom prompt",
            )
            app.apply_settings(new_settings)

            self.assertEqual(app.config.transcription_mode, "gemini")
            self.assertEqual(app.config.whisper_model_size, "medium")
            self.assertEqual(app.config.transcription_language, "en")
            self.assertEqual(app.config.speaker_device_index, 3)
            self.assertEqual(app.config.gemini_responder_models[0], "gemini-2.5-pro")
            self.assertFalse(app.config.auto_respond)
            self.assertEqual(app.config.response_interval, 3.0)
            self.assertEqual(app.config.interview_system_prompt, "Custom prompt")

            saved_cfg = AppConfig.load(Path(tmp) / "config.json")
            self.assertEqual(saved_cfg.transcription_mode, "gemini")
            self.assertEqual(saved_cfg.speaker_device_index, 3)

            mock_responder.set_auto_respond.assert_called_with(False)
            mock_responder.update_response_interval.assert_called_with(3)
            self.assertEqual(mock_responder.system_prompt, "Custom prompt")
            self.assertEqual(mock_responder.active_model, "gemini-2.5-pro")
            app.on_close()

    def test_mic_toggle_starts_and_stops_recorder(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)
            fake_recorder = MagicMock()
            fake_recorder.source = types.SimpleNamespace(
                SAMPLE_RATE=16000,
                SAMPLE_WIDTH=2,
                channels=1,
            )

            with patch.object(self.app_mod, "DefaultMicRecorder", return_value=fake_recorder):
                app.on_mic_toggle(True)
                self.assertTrue(app.config.mic_enabled)
                self.assertIs(app.mic_recorder, fake_recorder)
                fake_recorder.record_into_queue.assert_called_once_with(app.mic_queue)

                app.on_mic_toggle(False)
                self.assertFalse(app.config.mic_enabled)
                self.assertIsNone(app.mic_recorder)
                fake_recorder.stop.assert_called_once()

            app.on_close()

    def test_export_session_to_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, store, _ = self._create_app(tmp)
            store.add_transcript("Співрозмовник", "Що таке asyncio?")
            store.add_response("Це бібліотека для асинхронного I/O.", "gemini-3.5-flash-lite")

            md_path = app.export_session_to_file(Path(tmp) / "out.md")
            json_path = app.export_session_to_file(Path(tmp) / "out.json")

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Що таке asyncio?", md_text)
            self.assertIn("Це бібліотека для асинхронного I/O.", md_text)

            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["transcripts"][0]["text"], "Що таке asyncio?")
            self.assertEqual(parsed["responses"][0]["model_name"], "gemini-3.5-flash-lite")
            app.on_close()

    def test_main_cli_resolution_and_startup_config(self):
        self.assertEqual(self.main_mod.resolve_model_mode(["main.py"]), "local")
        self.assertEqual(self.main_mod.resolve_model_mode(["main.py", "--gemini"]), "gemini")
        self.assertEqual(self.main_mod.resolve_model_mode(["main.py", "--openai"]), "openai")

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "custom.json"
            AppConfig(transcription_mode="local", mic_enabled=False).save(cfg_path)
            cfg, resolved = self.main_mod.build_startup_config(
                ["main.py", "--config", str(cfg_path), "--gemini", "--mic"]
            )
            self.assertEqual(resolved, cfg_path)
            self.assertEqual(cfg.transcription_mode, "gemini")
            self.assertTrue(cfg.mic_enabled)

    def test_chat_send_stream_formula_rendering_and_session_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, store, _ = self._create_app(tmp)
            store.add_transcript("Співрозмовник", "Що таке формула Ейнштейна?")

            mock_responder = MagicMock()
            mock_responder.send_chat_message_stream.return_value = iter([
                StreamChunk(
                    text="Енергія визначається як $E = mc^2$.",
                    model_name="gemini-4-hydrogen",
                    ttft_seconds=0.2,
                    is_final=False,
                ),
                StreamChunk(
                    text="Енергія визначається як $E = mc^2$.\n\n$$E^2 = (pc)^2 + (m_0 c^2)^2$$",
                    model_name="gemini-4-hydrogen",
                    ttft_seconds=0.2,
                    is_final=True,
                ),
            ])
            app.responder = mock_responder

            sent = app.send_chat_message("Поясни формулу")
            self.assertTrue(sent)

            deadline = time.time() + 2.0
            while time.time() < deadline:
                app.process_pending_events()
                if not app._chat_streaming:
                    break
                time.sleep(0.02)

            self.assertFalse(app._chat_streaming)
            self.assertFalse(app.chat_composer.is_streaming())
            messages = app.chat_pane.get_messages()
            self.assertEqual(len(messages), 2)
            self.assertEqual(messages[0].role, "user")
            self.assertEqual(messages[1].role, "assistant")
            self.assertIn("$E = mc^2$", messages[1].content)

            call_kwargs = mock_responder.send_chat_message_stream.call_args.kwargs
            self.assertIn("Що таке формула Ейнштейна?", call_kwargs["transcript_context"])

            md_path = app.export_session_to_file(Path(tmp) / "chat_export.md")
            json_path = app.export_session_to_file(Path(tmp) / "chat_export.json")
            self.assertIn("Поясни формулу", md_path.read_text(encoding="utf-8"))
            exported = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(exported["chat_messages"]), 2)
            app.on_close()

    def test_chat_cancellation_regenerate_quick_actions_and_new_chat(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, store, _ = self._create_app(tmp)
            stream_started = threading.Event()
            stream_release = threading.Event()

            def _slow_stream(**kwargs):
                cancel_event = kwargs["cancel_event"]
                stream_started.set()
                yield StreamChunk(
                    text="Часткова відповідь...",
                    model_name="gemini-4-hydrogen",
                    ttft_seconds=0.1,
                    is_final=False,
                )
                stream_release.wait(timeout=2.0)
                yield StreamChunk(
                    text="Часткова відповідь...",
                    model_name="gemini-4-hydrogen",
                    ttft_seconds=0.1,
                    is_final=True,
                    cancelled=cancel_event.is_set(),
                )

            mock_responder = MagicMock()
            mock_responder.send_chat_message_stream.side_effect = _slow_stream
            app.responder = mock_responder

            app.send_chat_message("Розкажи про БПФ")
            self.assertTrue(stream_started.wait(timeout=1.0))
            app.process_pending_events()
            self.assertTrue(app.chat_composer.is_streaming())

            app.stop_chat_generation()
            stream_release.set()
            deadline = time.time() + 2.0
            while time.time() < deadline:
                app.process_pending_events()
                if not app._chat_streaming and len(store.snapshot().chat_messages) >= 2:
                    break
                time.sleep(0.02)

            self.assertFalse(app.chat_composer.is_streaming())
            self.assertTrue(store.snapshot().chat_messages[-1].cancelled)

            mock_responder.send_chat_message_stream.side_effect = None
            mock_responder.send_chat_message_stream.return_value = iter([
                StreamChunk(
                    text="Повна відповідь про БПФ.",
                    model_name="gemini-4-hydrogen",
                    ttft_seconds=0.1,
                    is_final=True,
                ),
            ])

            regen_ok = app.regenerate_chat_response()
            self.assertTrue(regen_ok)
            deadline = time.time() + 2.0
            while time.time() < deadline:
                app.process_pending_events()
                if not app._chat_streaming:
                    break
                time.sleep(0.02)

            self.assertEqual(app.chat_pane.get_last_assistant_text(), "Повна відповідь про БПФ.")

            app.chat_composer.set_text("def foo(): pass")
            app.on_quick_action(self.components.DEFAULT_QUICK_ACTIONS[0])
            deadline = time.time() + 2.0
            while time.time() < deadline:
                app.process_pending_events()
                if not app._chat_streaming:
                    break
                time.sleep(0.02)
            self.assertIn("def foo(): pass", app.chat_pane.get_messages()[-2].content)

            app.new_chat()
            self.assertEqual(len(app.chat_pane.get_messages()), 0)
            self.assertEqual(len(store.snapshot().chat_messages), 0)
            app.on_close()

    def test_instrument_controls_audio_activity_transcript_filter_and_chat_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, bus, _, _, _ = self._create_app(tmp)

            app.on_chat_context_toggle(False)
            self.assertFalse(app.config.include_transcript_context)

            bus.publish(
                TOPIC_TRANSCRIPT,
                {
                    "transcript": "Співрозмовник: [Python GIL]\nВи: [Asyncio loop]",
                    "entries": [{"speaker": "Співрозмовник", "text": "Python GIL"}],
                    "audio_level": 0.9,
                },
            )
            app.process_pending_events()
            self.assertIn("90%", app.header_bar.audio_activity_label.config["text"])

            app.transcript_pane.set_filter("Asyncio")
            self.assertEqual(app.transcript_pane.get_filtered_text(), "Ви: [Asyncio loop]")

            bus.publish(
                TOPIC_STATUS,
                {"component": "audio", "text": "Пауза", "kind": "idle", "active": False},
            )
            app.process_pending_events()
            self.assertIn("Тиша", app.header_bar.audio_activity_label.config["text"])

            new_settings = self.components.SettingsData(
                include_transcript_context=True,
                chat_system_prompt="New chat prompt",
                max_chat_history=40,
            )
            app.apply_settings(new_settings)
            self.assertTrue(app.config.include_transcript_context)
            self.assertTrue(app.chat_composer.is_context_enabled())
            self.assertEqual(app.config.chat_system_prompt, "New chat prompt")
            self.assertEqual(app.config.max_chat_history, 40)
            app.on_close()

    def test_unified_voice_and_typed_chat_with_transcript_pane_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, bus, _, _, _ = self._create_app(tmp)
            mock_responder = MagicMock()
            mock_responder.send_chat_message_stream.return_value = iter(
                [
                    StreamChunk(
                        text="Так, це черга подій.",
                        model_name="gemini-2.5-flash",
                        ttft_seconds=0.1,
                        is_final=True,
                    )
                ]
            )
            app.responder = mock_responder

            bus.publish(
                TOPIC_TRANSCRIPT,
                {
                    "transcript": "Співрозмовник: [Як працює asyncio?]",
                    "entries": [
                        {
                            "speaker": "Співрозмовник",
                            "text": "Як працює asyncio?",
                            "timestamp": "2026-11-20T12:00:00",
                        }
                    ],
                },
            )
            app.process_pending_events()

            self.assertTrue(app.send_chat_message("Поясни коротко"))
            deadline = time.time() + 2.0
            while time.time() < deadline:
                app.process_pending_events()
                if not app._chat_streaming:
                    break
                time.sleep(0.02)

            roles = [m.role for m in app.chat_pane.get_messages()]
            self.assertEqual(roles, ["voice", "user", "assistant"])
            self.assertEqual(app.chat_pane.get_messages()[0].timestamp, "12:00:00")

            self.assertTrue(app.transcript_visible)
            self.assertFalse(app.toggle_transcript_pane())
            self.assertFalse(app.transcript_pane.visible)
            self.assertIn("Показати", app.transcript_toggle_button.config["text"])

            self.assertTrue(app.toggle_transcript_pane())
            self.assertTrue(app.transcript_pane.visible)
            self.assertIn("Сховати", app.transcript_toggle_button.config["text"])
            app.on_close()

    def test_live_gemini_model_switching_updates_responder_and_persists_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)
            mock_responder = MagicMock()
            app.responder = mock_responder

            selected = app.set_active_model("gemini-4-hydrogen")
            self.assertEqual(selected, "gemini-4-hydrogen")
            self.assertEqual(app.model_var.get(), "gemini-4-hydrogen")
            self.assertEqual(app.config.active_responder_model, "gemini-4-hydrogen")
            self.assertEqual(app.config.gemini_responder_models[0], "gemini-4-hydrogen")
            mock_responder.set_active_model.assert_called_once_with("gemini-4-hydrogen")

            saved = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["gemini_responder_models"][0], "gemini-4-hydrogen")
            app.on_close()

    def test_per_widget_scaling_controls_apply_and_persist_widget_scales(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)

            applied_chat = app.set_widget_scale("chat", 1.25)
            applied_header = app.set_widget_scale("header", 0.50)  # clamped to 0.75
            self.assertAlmostEqual(applied_chat, 1.25)
            self.assertAlmostEqual(applied_header, 0.75)
            self.assertAlmostEqual(app.chat_pane.scale, 1.25)
            self.assertAlmostEqual(app.header_bar.scale, 0.75)

            popover = app.open_scale_popover()
            self.assertIsNotNone(popover)
            self.assertAlmostEqual(popover.get_scales()["chat"], 1.25)

            popover.reset_all()
            self.assertAlmostEqual(app.chat_pane.scale, 1.0)
            self.assertAlmostEqual(app.header_bar.scale, 1.0)
            for key in ("header", "toolbar", "transcript", "chat", "composer", "logs"):
                self.assertAlmostEqual(app.config.widget_scales[key], 1.0)

            saved = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["gemini_responder_models"][0], app.config.gemini_responder_models[0])
            app.on_close()

    def test_log_drawer_hidden_by_default_at_startup_and_toggles_with_splitter(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)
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
            app.on_close()

    def test_splitter_drag_updates_and_persists_layout_ratios(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, _, _, _, _ = self._create_app(tmp)
            app.workspace.winfo_width = lambda: 1000

            app._on_workspace_drag_start()
            app._on_workspace_drag(120)
            self.assertAlmostEqual(app.config.layout_ratios["transcript_ratio"], 0.50, places=3)

            app._on_composer_drag_start()
            app._on_composer_drag(-40)  # dragging up grows composer
            self.assertAlmostEqual(app.config.layout_ratios["composer_height"], 160.0)

            app._on_log_drag_start()
            app._on_log_drag(-30)  # dragging up grows log drawer
            self.assertAlmostEqual(app.config.layout_ratios["log_height"], 180.0)

            app._on_splitter_drag_end()
            saved = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(saved["layout_ratios"]["transcript_ratio"], 0.50, places=3)
            self.assertAlmostEqual(saved["layout_ratios"]["composer_height"], 160.0)
            self.assertAlmostEqual(saved["layout_ratios"]["log_height"], 180.0)
            app.on_close()
