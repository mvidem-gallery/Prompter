"""Unit tests for ui.components view-models, isolation, and widget behavior."""

from __future__ import annotations

import ast
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)


def _build_fake_ctk_module() -> types.ModuleType:
    """Create a minimal in-memory fake customtkinter module for headless tests."""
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
            self.grid_calls = []
            self.pack_calls = []
            self.visible = True
            self.destroyed = False

        def grid(self, *args, **kwargs):
            self.visible = True
            self.grid_calls.append((args, kwargs))

        def grid_remove(self):
            self.visible = False

        def pack(self, *args, **kwargs):
            self.pack_calls.append((args, kwargs))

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

    class _Textbox(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._content = ""
            self.tags = {}
            self.seen = []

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

        def see(self, index):
            self.seen.append(index)

    class _Slider(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._value = 0

        def set(self, value):
            self._value = value

        def get(self):
            return self._value

    class _Toplevel(_Widget):
        def title(self, _text):
            pass

        def geometry(self, _geo):
            pass

        def resizable(self, _w, _h):
            pass

        def transient(self, _master):
            pass

        def grab_set(self):
            pass

        def protocol(self, _name, _cb):
            pass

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


FORBIDDEN_IMPORT_PREFIXES = (
    "backend",
    "AppLogger",
    "AudioRecorder",
    "AudioTranscriber",
    "GeminiResponder",
    "TranscriberModels",
)


class IsolationTests(unittest.TestCase):
    def test_ui_modules_do_not_import_backend_or_legacy_globals(self):
        ui_root = Path(__file__).resolve().parents[2] / "src" / "ui"
        py_files = [
            p for p in ui_root.rglob("*.py")
            if p.resolve() != (ui_root / "app.py").resolve()
        ]
        self.assertGreaterEqual(len(py_files), 8)

        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for prefix in FORBIDDEN_IMPORT_PREFIXES:
                            self.assertFalse(
                                alias.name.startswith(prefix),
                                msg=f"{path.name} must not import {alias.name}",
                            )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    for prefix in FORBIDDEN_IMPORT_PREFIXES:
                        self.assertFalse(
                            node.module.startswith(prefix),
                            msg=f"{path.name} must not import from {node.module}",
                        )


class ComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_fake_ctk_module()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
        cls.components = importlib.import_module("ui.components")
        cls.theme = importlib.import_module("ui.theme")

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if mod_name == "ui.components" or mod_name.startswith("ui.components."):
                sys.modules.pop(mod_name, None)
        cls._patcher.stop()

    def test_pure_formatters(self):
        self.assertEqual(self.components.format_pill_text("Whisper", "Готово"), "Whisper: Готово")
        self.assertEqual(self.components.format_pill_text("Whisper", ""), "Whisper: —")
        self.assertEqual(self.components.format_interval_label(3), "Затримка: 3 с")

        txt, fg, _ = self.components.format_logs_button_state(False, 5, 0)
        self.assertEqual(txt, "Логи (5)")
        self.assertEqual(fg, self.theme.COLORS["btn_neutral"])

        txt_err, fg_err, _ = self.components.format_logs_button_state(True, 7, 2)
        self.assertEqual(txt_err, "Сховати логи (7 • !2)")
        self.assertEqual(fg_err, self.theme.COLORS["btn_error"])

    def test_settings_data_validation_and_roundtrip(self):
        data = self.components.SettingsData.from_dict(
            {
                "stt_mode": "invalid-mode",
                "response_interval": 99,
                "auto_respond": False,
                "system_prompt": "Be concise",
            }
        )
        self.assertEqual(data.stt_mode, "local")
        self.assertEqual(data.response_interval, 5)
        self.assertFalse(data.auto_respond)
        self.assertEqual(data.system_prompt, "Be concise")

        roundtrip = self.components.SettingsData.from_dict(data.to_dict())
        self.assertEqual(roundtrip, data)
        self.assertFalse(self.components.SettingsData().auto_respond)
        self.assertFalse(self.components.SettingsData.from_dict({}).auto_respond)

    def test_header_bar_updates_status_pills(self):
        clicked = []
        header = self.components.HeaderBar(
            master=None,
            on_settings_click=lambda: clicked.append(True),
        )
        self.assertIsNotNone(header.settings_button)
        header.settings_button.config["command"]()
        self.assertEqual(clicked, [True])

        header.update_statuses(
            {
                "audio": {"text": "Підключено", "kind": "ok"},
                "gemini": {"text": "Помилка", "kind": "error"},
            }
        )
        audio_pill, audio_lbl, _ = header._pills["audio"]
        self.assertEqual(audio_pill.config["fg_color"], self.theme.STATUS_STYLES["ok"][0])
        self.assertEqual(audio_lbl.config["text"], "Динаміки: Підключено")
        self.assertEqual(audio_lbl.config["text_color"], self.theme.STATUS_STYLES["ok"][1])

        _, whisper_lbl, _ = header._pills["whisper"]
        self.assertEqual(whisper_lbl.config["text"], "Whisper: —")

    def test_action_toolbar_states_and_callbacks(self):
        events = []
        toolbar = self.components.ActionToolbar(
            master=None,
            auto_respond=True,
            response_interval=2,
            on_auto_toggle=lambda val: events.append(("auto", val)),
            on_interval_change=lambda val: events.append(("interval", val)),
        )
        self.assertEqual(toolbar.pause_button.config["state"], "disabled")
        toolbar.set_pipeline_ready(True)
        self.assertEqual(toolbar.pause_button.config["state"], "normal")
        self.assertEqual(toolbar.respond_button.config["state"], "normal")

        toolbar.set_paused(True)
        self.assertEqual(toolbar.pause_button.config["text"], "Продовжити")
        self.assertEqual(toolbar.pause_button.config["fg_color"], self.theme.COLORS["btn_paused"])

        toolbar.set_paused(False)
        self.assertEqual(toolbar.pause_button.config["text"], "Пауза")

        toolbar.set_copy_feedback(True)
        self.assertEqual(toolbar.copy_answer_button.config["text"], "Скопійовано ✓")
        toolbar.set_copy_feedback(False)
        self.assertEqual(toolbar.copy_answer_button.config["text"], "Копіювати відповідь")

        toolbar.auto_respond_var.set(False)
        toolbar._handle_auto_toggle()
        toolbar._handle_interval_change(3.6)
        self.assertEqual(events, [("auto", False), ("interval", 4)])
        self.assertEqual(toolbar.interval_label.config["text"], "Затримка: 4 с")

        toolbar.update_logs_button(visible=True, total_count=4, error_count=1)
        self.assertEqual(toolbar.logs_button.config["text"], "Сховати логи (4 • !1)")

    def test_transcript_and_response_panes_deduplicate_updates(self):
        copied = []
        tp = self.components.TranscriptPane(
            master=None,
            initial_text="Init",
            on_copy=lambda txt: copied.append(txt),
        )
        self.assertFalse(tp.set_text("Init"))
        self.assertTrue(tp.set_text("Hello world"))
        self.assertEqual(tp.get_text(), "Hello world")
        tp.copy_button.config["command"]()
        self.assertEqual(copied, ["Hello world"])
        tp.clear("Waiting...")
        self.assertEqual(tp.get_text(), "Waiting...")

        rp = self.components.ResponsePane(master=None, initial_status="Ready", initial_text="Start")
        self.assertFalse(rp.set_status("Ready"))
        self.assertTrue(rp.set_status("Streaming..."))
        self.assertFalse(rp.set_text("Start"))
        self.assertTrue(rp.set_text("Answer 1"))
        self.assertEqual(rp.get_text(), "Answer 1")
        rp.clear("Cleared")
        self.assertEqual(rp.get_text(), "Cleared")

    def test_settings_modal_collects_and_saves(self):
        saved = []
        modal = self.components.SettingsModal(
            master=None,
            initial_settings=self.components.SettingsData(
                stt_mode="gemini",
                whisper_model="medium",
                audio_device="Speakers",
                auto_respond=False,
                response_interval=3,
                system_prompt="Help me",
            ),
            available_devices=("default",),
            on_save=lambda data: saved.append(data),
        )
        modal.stt_mode_var.set("openai")
        modal.interval_var.set(4)
        modal._handle_save()
        self.assertTrue(modal.destroyed)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].stt_mode, "openai")
        self.assertEqual(saved[0].audio_device, "Speakers")
        self.assertEqual(saved[0].response_interval, 4)

    def test_log_drawer_visibility_and_counts(self):
        drawer = self.components.LogDrawer(master=None, initially_visible=False)
        self.assertFalse(drawer.is_visible)
        self.assertTrue(drawer.toggle())
        self.assertTrue(drawer.is_visible)

        total, errors = drawer.append_logs(
            [
                (1, "INFO", "Started"),
                (2, "ERROR", "Boom"),
                (3, "WARNING", "Careful"),
            ]
        )
        self.assertEqual((total, errors), (3, 1))
        self.assertIn("Boom", drawer.textbox.get("0.0", "end"))
        self.assertEqual(drawer.textbox.seen[-1], "end")

        drawer.clear()
        self.assertEqual((drawer.total_count, drawer.error_count), (0, 0))
        self.assertEqual(drawer.textbox.get("0.0", "end"), "")


if __name__ == "__main__":
    unittest.main()
