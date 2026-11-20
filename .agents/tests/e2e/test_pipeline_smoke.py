"""End-to-end smoke tests verifying the redesigned Prompter pipeline.

Covers:
    AppConfig -> EventBus -> mocked AudioTranscriber -> mocked GeminiResponder
    -> SessionStore & exporter -> PrompterApp UI controller (headless).
"""

from __future__ import annotations

from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import queue
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import MagicMock, patch

_SRC_DIR = str(Path(__file__).resolve().parents[3] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.audio.transcriber import AudioTranscriber
from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_RESPONSE
from backend.core.logging import LogManager
from backend.providers.gemini import GeminiResponder
from backend.session.exporter import export_session
from backend.session.store import SessionData, SessionStore

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_session.json"


def _build_fake_ctk_module() -> types.ModuleType:
    """Create a headless fake customtkinter module for E2E UI controller smoke tests."""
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
    fake.CTkEntry = _Widget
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


class PipelineE2ESmokeTests(unittest.TestCase):
    """End-to-end smoke tests for the redesigned modular pipeline."""

    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_fake_ctk_module()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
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

    def test_fixture_roundtrip_and_export(self):
        """Verify cross-boundary fixture deserializes into AppConfig/SessionData and exports."""
        raw = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        cfg = AppConfig.from_dict(raw["config"])
        session = SessionData.from_dict(raw["session"])

        self.assertEqual(cfg.transcription_mode, "local")
        self.assertEqual(session.session_id, "e2e-smoke-001")
        self.assertEqual(len(session.transcripts), 1)
        self.assertEqual(len(session.responses), 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = Path(tmp_dir) / "fixture.md"
            export_session(session, md_path, fmt="md")
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Розкажіть про GIL у Python.", md_text)
            self.assertIn("gemini-3.5-flash-lite", md_text)

    def test_full_pipeline_config_to_ui_and_export(self):
        """Verify config -> EventBus -> AudioTranscriber -> GeminiResponder -> SessionStore/export -> PrompterApp."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            cfg_path = tmp_root / "config.json"
            sessions_dir = tmp_root / "sessions"

            initial_cfg = AppConfig(
                transcription_mode="local",
                response_interval=0.0,
                auto_respond=True,
                sessions_dir=str(sessions_dir),
            )
            initial_cfg.save(cfg_path)
            loaded_cfg = AppConfig.load(cfg_path)
            self.assertEqual(loaded_cfg.sessions_dir, str(sessions_dir))

            bus = EventBus()
            log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
            store = SessionStore(event_bus=bus)
            root = self._fake_ctk.CTk()

            app = self.app_mod.PrompterApp(
                root,
                config=loaded_cfg,
                config_path=cfg_path,
                event_bus=bus,
                log_manager=log_mgr,
                session_store=store,
                auto_start=False,
            )

            speaker_source = types.SimpleNamespace(
                SAMPLE_RATE=16000,
                SAMPLE_WIDTH=2,
                channels=1,
            )

            class _FakeTranscriber:
                def get_transcription(self, wav_file_path: str) -> str:
                    self.last_wav_path = wav_file_path
                    return "Розкажіть про GIL у Python."

            fake_stt = _FakeTranscriber()

            transcriber = AudioTranscriber(
                mic_source=None,
                speaker_source=speaker_source,
                model=fake_stt,
                config=loaded_cfg,
                log_manager=log_mgr,
                event_bus=bus,
            )

            mock_client = MagicMock()
            mock_client.models.generate_content_stream.return_value = [
                types.SimpleNamespace(text="GIL — це глобальне блокування інтерпретатора, "),
                types.SimpleNamespace(text="яке синхронізує доступ до об'єктів Python."),
            ]
            responder = GeminiResponder(
                models=("gemini-3.5-flash-lite",),
                response_interval=0.0,
                log_manager=log_mgr,
                event_bus=bus,
                client=mock_client,
                types_module=_build_fake_genai_types(),
            )
            responder.set_auto_respond(loaded_cfg.auto_respond)

            app.transcriber = transcriber
            app.responder = responder
            app._on_pipeline_ready()

            final_response_seen = threading.Event()

            def _on_response(event):
                if event.payload.get("is_final"):
                    final_response_seen.set()

            unsub_resp = bus.subscribe(TOPIC_RESPONSE, _on_response)
            stop_event = threading.Event()
            responder_thread = threading.Thread(
                target=responder.respond_to_transcriber,
                args=(transcriber,),
                kwargs={"stop_event": stop_event},
                daemon=True,
            )
            responder_thread.start()

            try:
                speaker_queue: queue.Queue[tuple[bytes, datetime]] = queue.Queue()
                speaker_queue.put((b"\x01\x00" * 1600, datetime.now(timezone.utc)))

                changed = transcriber.process_pending(speaker_queue)
                self.assertTrue(changed)
                self.assertTrue(
                    final_response_seen.wait(timeout=3.0),
                    "Timed out waiting for mocked GeminiResponder final response event.",
                )
            finally:
                stop_event.set()
                transcriber.transcript_changed_event.set()
                responder_thread.join(timeout=2.0)
                unsub_resp()

            processed = app.process_pending_events()
            self.assertGreater(processed, 0)

            transcript_ui = app.transcript_pane.textbox.get("0.0", "end")
            self.assertIn("Розкажіть про GIL у Python.", transcript_ui)
            chat_messages = app.chat_pane.get_messages()
            self.assertTrue(
                any(m.role == "voice" and "Розкажіть про GIL у Python." in m.content for m in chat_messages),
                "Expected voice transcript message in unified ChatPane.",
            )
            self.assertIn(
                "GIL — це глобальне блокування інтерпретатора",
                app.chat_pane.get_last_assistant_text(),
            )

            snapshot = app.session_store.snapshot()
            self.assertEqual(len(snapshot.transcripts), 1)
            self.assertEqual(len(snapshot.responses), 1)
            self.assertEqual(snapshot.transcripts[0].text, "Розкажіть про GIL у Python.")

            md_path = tmp_root / "exports" / "smoke.md"
            json_path = tmp_root / "exports" / "smoke.json"
            app.export_session_to_file(md_path, fmt="md")
            app.export_session_to_file(json_path, fmt="json")

            self.assertTrue(md_path.is_file())
            self.assertIn("Розкажіть про GIL у Python.", md_path.read_text(encoding="utf-8"))
            exported_payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(exported_payload["transcripts"]), 1)
            self.assertEqual(len(exported_payload["responses"]), 1)

            app.on_close()
            self.assertTrue(root.destroyed)
            saved_sessions = list(sessions_dir.glob("session_*.json"))
            self.assertEqual(len(saved_sessions), 1)

    def test_pipeline_auto_init_with_mocked_recorders_and_providers(self):
        """Verify PrompterApp(auto_start=True) initializes recorders, transcriber, and responder."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            cfg = AppConfig(
                transcription_mode="local",
                response_interval=0.0,
                sessions_dir=str(tmp_root / "sessions"),
            )
            bus = EventBus()
            log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
            store = SessionStore(event_bus=bus)
            root = self._fake_ctk.CTk()

            mock_speaker_rec = MagicMock()
            mock_speaker_rec.source = types.SimpleNamespace(
                SAMPLE_RATE=16000,
                SAMPLE_WIDTH=2,
                channels=1,
            )
            mock_stt = MagicMock()
            mock_stt.get_transcription.return_value = ""
            mock_client = MagicMock()
            mock_client.models.generate_content_stream.return_value = []

            def _fake_responder(**kwargs):
                return GeminiResponder(
                    models=kwargs["models"],
                    response_interval=kwargs["response_interval"],
                    system_prompt=kwargs["system_prompt"],
                    log_manager=kwargs["log_manager"],
                    event_bus=kwargs["event_bus"],
                    client=mock_client,
                    types_module=_build_fake_genai_types(),
                )

            with (
                patch.object(self.app_mod, "DefaultSpeakerRecorder", return_value=mock_speaker_rec),
                patch.object(self.app_mod, "create_transcriber", return_value=mock_stt),
                patch.object(self.app_mod, "GeminiResponder", side_effect=_fake_responder),
            ):
                app = self.app_mod.PrompterApp(
                    root,
                    config=cfg,
                    config_path=tmp_root / "config.json",
                    event_bus=bus,
                    log_manager=log_mgr,
                    session_store=store,
                    auto_start=True,
                )
                try:
                    deadline = threading.Event()
                    for _ in range(30):
                        for _, _, cb in list(root.after_calls):
                            if getattr(cb, "__name__", "") == "_on_pipeline_ready":
                                cb()
                        if app.pipeline_ready:
                            break
                        deadline.wait(0.05)

                    self.assertTrue(app.pipeline_ready)
                    self.assertIsNotNone(app.transcriber)
                    self.assertIsNotNone(app.responder)
                    mock_speaker_rec.record_into_queue.assert_called_once()
                finally:
                    app.on_close()


if __name__ == "__main__":
    unittest.main()
