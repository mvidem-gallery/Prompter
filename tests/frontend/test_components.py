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
        self.assertEqual(self.components.format_status_text("Whisper", "Готово"), "Whisper: Готово")
        self.assertEqual(self.components.format_status_text("Whisper", ""), "Whisper: —")
        self.assertEqual(self.components.format_elapsed(0), "00:00")
        self.assertEqual(self.components.format_elapsed(75.9), "01:15")
        self.assertEqual(self.components.format_elapsed(3725), "1:02:05")

        txt, fg, _ = self.components.format_logs_button_state(False, 5, 0)
        self.assertEqual(txt, "logs ▴ (5)")
        self.assertEqual(fg, self.theme.COLORS["bg_transparent"])

        txt_err, fg_err, _ = self.components.format_logs_button_state(True, 7, 2)
        self.assertEqual(txt_err, "logs ▾ (7 • !2)")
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

    def test_status_footer_dots_buttons_and_callbacks(self):
        events = []
        footer = self.components.StatusFooter(
            master=None,
            on_manual_respond=lambda: events.append("respond"),
            on_export=lambda: events.append("export"),
            on_clear_session=lambda: events.append("clear"),
            on_toggle_logs=lambda: events.append("logs"),
            on_open_scale=lambda: events.append("scale"),
        )
        self.assertEqual(list(footer._entries), ["audio", "whisper", "gemini"])
        self.assertEqual(footer.respond_button.config["state"], "disabled")
        footer.set_pipeline_ready(True)
        self.assertEqual(footer.respond_button.config["state"], "normal")

        footer.update_statuses(
            {
                "audio": {"text": "Підключено", "kind": "ok"},
                "gemini": {"text": "Помилка", "kind": "error"},
            }
        )
        dot, label, _ = footer._entries["audio"]
        self.assertEqual(dot.config["text_color"], self.theme.STATUS_STYLES["ok"][1])
        self.assertEqual(label.config["text"], "Audio: Підключено")
        self.assertEqual(footer._entries["gemini"][0].config["text_color"], self.theme.STATUS_STYLES["error"][1])
        self.assertEqual(footer._entries["gemini"][1].config["text"], "AI: Помилка")
        self.assertEqual(footer._entries["whisper"][1].config["text"], "Whisper: —")

        for button in (
            footer.respond_button,
            footer.export_button,
            footer.clear_button,
            footer.logs_button,
            footer.scale_button,
        ):
            button.config["command"]()
        self.assertEqual(events, ["respond", "export", "clear", "logs", "scale"])

        footer.update_logs_button(visible=True, total_count=4, error_count=1)
        self.assertEqual(footer.logs_button.config["text"], "logs ▾ (4 • !1)")
        self.assertEqual(footer.logs_button.config["fg_color"], self.theme.COLORS["btn_error"])

    def _make_command_bar(self, events, **overrides):
        kwargs = dict(
            master=None,
            profiles=[("default", "Default"), ("tech", "Tech")],
            active_profile_id="default",
            transcriber_models=("gemini-2.5-flash", "gemini-3.1-flash-lite"),
            gemini_models=("gemini-2.5-pro", "gemini-3.5-flash-lite"),
            claude_models=("claude-sonnet-4-5", "claude-opus-4-1"),
            on_toggle_recording=lambda: events.append(("rec",)),
            on_toggle_live=lambda v: events.append(("live", v)),
            on_toggle_mic=lambda v: events.append(("mic", v)),
            on_select_profile=lambda pid: events.append(("profile", pid)),
            on_manage_profiles=lambda: events.append(("manage",)),
            on_stt_change=lambda mode, model: events.append(("stt", mode, model)),
            on_ai_change=lambda prov, model: events.append(("ai", prov, model)),
            on_restart_recording=lambda: events.append(("restart",)),
            on_toggle_theme=lambda: events.append(("theme",)),
            on_open_settings=lambda: events.append(("settings",)),
        )
        kwargs.update(overrides)
        return self.components.CommandBar(**kwargs)

    def test_command_bar_rec_timer_and_toggle_states(self):
        events = []
        bar = self._make_command_bar(events)
        self.assertEqual(bar.rec_button.config["state"], "disabled")
        bar.set_pipeline_ready(True)
        self.assertEqual(bar.rec_button.config["state"], "normal")
        self.assertEqual(bar.rec_button.config["text"], "● REC")

        bar.set_recording(True, 0)
        self.assertEqual(bar.rec_button.config["text"], "■ REC 00:00")
        self.assertEqual(bar.rec_button.config["fg_color"], self.theme.COLORS["btn_danger"])
        self.assertFalse(bar.set_elapsed(0.4))  # same whole second: no relabel
        self.assertTrue(bar.set_elapsed(65.2))
        self.assertEqual(bar.rec_button.config["text"], "■ REC 01:05")
        bar.set_recording(False)
        self.assertEqual(bar.rec_button.config["text"], "● REC")
        self.assertFalse(bar.set_elapsed(5))
        self.assertEqual(bar.rec_button.config["fg_color"], self.theme.COLORS["accent_gemini"])

        # Live / Mic: clear on/off states and callbacks with the new value.
        self.assertEqual(bar.live_button.config["text"], "Live ○")
        self.assertEqual(bar.live_button.config["fg_color"], self.theme.COLORS["btn_neutral"])
        bar.live_button.config["command"]()
        self.assertEqual(bar.live_button.config["text"], "Live ◉")
        self.assertEqual(bar.live_button.config["fg_color"], self.theme.COLORS["accent_live"])
        bar.mic_button.config["command"]()
        self.assertEqual(bar.mic_button.config["text"], "Mic ◉")
        bar.mic_button.config["command"]()
        self.assertEqual(bar.mic_button.config["text"], "Mic ○")
        bar.rec_button.config["command"]()
        bar.theme_button.config["command"]()
        bar.settings_button.config["command"]()
        self.assertEqual(
            events,
            [("live", True), ("mic", True), ("mic", False), ("rec",), ("theme",), ("settings",)],
        )

    def test_command_bar_profile_menu_and_manage_entry(self):
        events = []
        bar = self._make_command_bar(events)
        self.assertEqual(bar.profile_var.get(), "Default")
        self.assertEqual(bar.profile_menu.config["values"], ["Default", "Tech", "Керувати…"])
        bar._handle_profile("Tech")
        bar._handle_profile("Керувати…")
        self.assertEqual(events, [("profile", "tech"), ("manage",)])
        # The manage entry is an action: the visible value stays the active profile.
        self.assertEqual(bar.profile_var.get(), "Tech")

    def test_command_bar_stt_machines_and_models_match_react_values(self):
        events = []
        bar = self._make_command_bar(events, stt_mode="local", stt_model="base")
        self.assertEqual(
            bar.stt_machine_menu.config["values"], ["Local", "Remote", "Gemini", "OpenAI"]
        )
        self.assertEqual(
            bar.stt_model_menu.config["values"],
            ["tiny", "base", "small", "medium", "large-v3", "large-v3-turbo"],
        )
        bar.set_stt("remote", "large-v3-turbo")
        self.assertEqual(
            bar.stt_model_menu.config["values"],
            ["large-v3-turbo", "large-v3", "distil-large-v3", "medium", "small"],
        )
        self.assertEqual(bar.stt_machine_var.get(), "Remote")
        bar.set_stt("remote", "my-custom")
        self.assertEqual(bar.stt_model_menu.config["values"][0], "my-custom")
        bar.set_stt("gemini", "gemini-2.5-flash")
        self.assertEqual(
            bar.stt_model_menu.config["values"], ["gemini-2.5-flash", "gemini-3.1-flash-lite"]
        )
        bar.set_stt("openai", "whisper-1")
        self.assertEqual(bar.stt_model_menu.config["values"], ["whisper-1"])
        self.assertEqual(self.components.OPENAI_STT_MODEL, "whisper-1")

        bar._handle_stt_machine("OpenAI")
        bar._handle_stt_model("whisper-1")
        self.assertEqual(events, [("stt", "openai", None), ("stt", "openai", "whisper-1")])

        # Without a controller callback the bar still updates itself.
        solo = self.components.CommandBar(master=None, stt_mode="local", stt_model="base")
        solo._handle_stt_machine("Remote")
        self.assertEqual(solo.stt_mode, "remote")
        self.assertEqual(solo.stt_model, "large-v3-turbo")

    def test_command_bar_ai_provider_keeps_active_model_inside_provider(self):
        events = []
        bar = self._make_command_bar(events, provider="gemini", ai_model="gemini-2.5-pro")
        self.assertEqual(bar.ai_provider_menu.config["values"], ["Gemini", "Claude"])
        self.assertEqual(bar.ai_model_menu.config["values"], ["gemini-2.5-pro", "gemini-3.5-flash-lite"])
        bar._handle_ai_provider("Claude")
        bar._handle_ai_model("claude-opus-4-1")
        self.assertEqual(events, [("ai", "claude", None), ("ai", "gemini", "claude-opus-4-1")])

        resolve = self.components.resolve_ai_model
        gem, cla = ("gemini-2.5-pro",), ("claude-sonnet-4-5", "claude-opus-4-1")
        self.assertEqual(resolve("claude", "gemini-2.5-pro", gem, cla), "claude-sonnet-4-5")
        self.assertEqual(resolve("claude", "claude-opus-4-1", gem, cla), "claude-opus-4-1")
        self.assertEqual(resolve("gemini", "claude-opus-4-1", gem, cla), "gemini-2.5-pro")

        bar.set_ai("claude", "claude-opus-4-1")
        self.assertEqual(bar.ai_provider_var.get(), "Claude")
        self.assertEqual(bar.ai_model_menu.config["values"], ["claude-sonnet-4-5", "claude-opus-4-1"])

    def test_command_bar_restart_action_visibility_and_theme_glyph(self):
        events = []
        bar = self._make_command_bar(events, theme="dark")
        self.assertEqual(self.components.RESTART_LABEL, "Застосувати й перезапустити запис")
        self.assertEqual(bar.restart_button.config["text"], self.components.RESTART_LABEL)
        self.assertFalse(bar.restart_visible)
        self.assertFalse(bar.restart_button.visible)
        bar.set_restart_needed(True)
        self.assertTrue(bar.restart_button.visible)
        bar.restart_button.config["command"]()
        self.assertEqual(events, [("restart",)])
        bar.set_restart_needed(False)
        self.assertFalse(bar.restart_button.visible)

        self.assertEqual(bar.theme_button.config["text"], "☀")
        bar.set_theme("light")
        self.assertEqual(bar.theme_button.config["text"], "☾")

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
