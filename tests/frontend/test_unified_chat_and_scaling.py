"""Unit tests for T-013: unified voice+chat feed, per-widget scaling, WidgetScalePopover, and expanded SettingsModal."""

from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from ui import theme
from ui.rendering.formula_renderer import FormulaRenderer


def _build_fake_ctk() -> types.ModuleType:
    """Create a headless fake customtkinter module for T-013 widget tests."""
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
            self.children: list[_Widget] = []
            if master is not None and hasattr(master, "children"):
                master.children.append(self)
            self.bindings: dict[str, object] = {}
            self.destroyed = False

        def grid(self, *args, **kwargs):
            pass

        def grid_remove(self):
            pass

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

        def bind(self, sequence, func):
            self.bindings[sequence] = func

        def winfo_children(self):
            return list(self.children)

        def destroy(self):
            self.destroyed = True
            if self.master is not None and hasattr(self.master, "children"):
                if self in self.master.children:
                    self.master.children.remove(self)

    class _Textbox(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._content = ""

        def delete(self, _start, _end):
            self._content = ""

        def insert(self, index, text, _tag=None):
            if index == "0.0":
                self._content = text + self._content
            else:
                self._content += text

        def get(self, _start, _end):
            return self._content

        def tag_config(self, _tag, **_kwargs):
            pass

        def see(self, _index):
            pass

    class _Slider(_Widget):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._value = 1.0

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


class UnifiedChatAndScalingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_fake_ctk()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
        for mod_name in list(sys.modules.keys()):
            if mod_name == "ui.components" or mod_name.startswith("ui.components."):
                sys.modules.pop(mod_name, None)
        cls.components = importlib.import_module("ui.components")

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if mod_name == "ui.components" or mod_name.startswith("ui.components."):
                sys.modules.pop(mod_name, None)
        cls._patcher.stop()

    def test_theme_scale_helpers_clamp_and_scale_fonts(self):
        self.assertEqual(theme.clamp_widget_scale(0.1), theme.WIDGET_SCALE_MIN)
        self.assertEqual(theme.clamp_widget_scale(3.0), theme.WIDGET_SCALE_MAX)
        self.assertEqual(theme.clamp_widget_scale(float("nan")), 1.0)
        self.assertEqual(theme.clamp_widget_scale("bad"), 1.0)

        scaled = theme.scale_font(("Segoe UI", 14, "bold"), 1.5)
        self.assertEqual(scaled, ("Segoe UI", 21, "bold"))
        min_scaled = theme.scale_font(("Segoe UI", 8), 0.75)
        self.assertEqual(min_scaled, ("Segoe UI", 8))

    def test_chat_pane_unified_voice_user_and_assistant_feed(self):
        copied: list[str] = []
        pane = self.components.ChatPane(
            master=None,
            on_copy_message=lambda txt: copied.append(txt),
        )
        self.assertEqual(self.components.format_message_role_label("voice"), "🎙 Співрозмовник")
        self.assertEqual(
            self.components.format_message_role_label("voice", "Інтерв'юер"),
            "🎙 Інтерв'юер",
        )

        voice_msg = pane.add_voice_message(
            "Розкажіть про GIL у Python.",
            speaker="Інтерв'юер",
            timestamp="12:00",
        )
        user_msg = pane.add_user_message("Поясни коротко.")
        assistant_msg = pane.set_assistant_message("GIL — це глобальне блокування інтерпретатора.")

        messages = pane.get_messages()
        self.assertEqual([m.role for m in messages], ["voice", "user", "assistant"])
        self.assertEqual(voice_msg.speaker, "Інтерв'юер")
        self.assertIsNone(pane._empty_label)

        voice_card_info = pane._card_widgets[voice_msg.id]
        self.assertEqual(voice_card_info["badge"].config["text"], "🎙 Інтерв'юер")
        self.assertEqual(voice_card_info["status"].config["text"], "12:00")
        voice_card_info["buttons"][0].config["command"]()
        self.assertEqual(copied, ["Розкажіть про GIL у Python."])
        self.assertEqual(assistant_msg.role, "assistant")
        self.assertEqual(user_msg.role, "user")

    def test_formula_renderer_set_scale_updates_font_sizes_and_dpi(self):
        renderer = FormulaRenderer(dpi=200, inline_font_size=12.0, block_font_size=16.0)
        clamped = renderer.set_scale(1.25)
        self.assertEqual(clamped, 1.25)
        self.assertEqual(renderer.ui_scale, 1.25)
        self.assertEqual(renderer.inline_font_size, 15.0)
        self.assertEqual(renderer.block_font_size, 20.0)
        self.assertEqual(renderer.dpi, 250)

        self.assertEqual(renderer.set_scale(5.0), theme.WIDGET_SCALE_MAX)

    def test_all_main_widgets_support_set_scale(self):
        header = self.components.CommandBar(master=None)
        toolbar = self.components.StatusFooter(master=None, on_export=lambda: None)
        transcript = self.components.TranscriptPane(master=None, initial_text="Hello")
        chat = self.components.ChatPane(master=None, on_new_chat=lambda: None)
        chat.add_voice_message("Voice turn")
        chat.add_user_message("User turn")
        chat.set_assistant_message("Assistant turn")
        composer = self.components.ChatComposer(master=None)
        logs = self.components.LogDrawer(master=None)

        for widget in (header, toolbar, transcript, chat, composer, logs):
            applied = widget.set_scale(1.3)
            self.assertEqual(applied, 1.3)
            self.assertEqual(widget.scale, 1.3)

        self.assertEqual(header.rec_button.config["font"], theme.scale_font(theme.FONTS["chip"], 1.3))
        self.assertEqual(header.stt_model_menu.config["font"], theme.scale_font(theme.FONTS["label"], 1.3))
        self.assertEqual(toolbar.logs_button.config["font"], theme.scale_font(theme.FONTS["caption"], 1.3))
        self.assertEqual(transcript.textbox.config["font"], theme.scale_font(theme.FONTS["transcript"], 1.3))
        self.assertEqual(chat.formula_renderer.ui_scale, 1.3)
        self.assertEqual(composer.textbox.config["font"], theme.scale_font(theme.FONTS["chat_input"], 1.3))
        self.assertEqual(logs.textbox.config["font"], theme.scale_font(theme.FONTS["mono"], 1.3))

        # Clamping bounds
        self.assertEqual(header.set_scale(0.1), theme.WIDGET_SCALE_MIN)
        self.assertEqual(chat.set_scale(9.9), theme.WIDGET_SCALE_MAX)

    def test_widget_scale_popover_sliders_steppers_and_reset(self):
        changes: list[tuple[str, float]] = []
        resets: list[dict[str, float]] = []
        popover = self.components.WidgetScalePopover(
            master=None,
            initial_scales={"chat": 1.25, "header": 0.5},
            on_scale_change=lambda k, v: changes.append((k, v)),
            on_reset=lambda scales: resets.append(scales),
        )

        scales = popover.get_scales()
        self.assertEqual(scales["chat"], 1.25)
        self.assertEqual(scales["header"], theme.WIDGET_SCALE_MIN)
        self.assertEqual(popover._percent_labels["chat"].config["text"], "125%")

        popover._plus_buttons["chat"].config["command"]()
        self.assertEqual(popover.get_scales()["chat"], 1.3)
        self.assertEqual(popover._percent_labels["chat"].config["text"], "130%")
        self.assertEqual(changes[-1], ("chat", 1.3))

        popover._minus_buttons["chat"].config["command"]()
        self.assertEqual(popover.get_scales()["chat"], 1.25)

        popover.reset_button.config["command"]()
        self.assertEqual(len(resets), 1)
        self.assertTrue(all(v == 1.0 for v in popover.get_scales().values()))
        self.assertEqual(popover._percent_labels["chat"].config["text"], "100%")

    def test_expanded_settings_modal_models_and_custom_entry(self):
        self.assertIn("gemini-4-hydrogen", self.components.AVAILABLE_GEMINI_MODELS)
        self.assertIn("gemini-3.5-flash-lite", self.components.AVAILABLE_GEMINI_TRANSCRIBER_MODELS)

        saved: list[object] = []
        modal = self.components.SettingsModal(
            master=None,
            initial_settings=self.components.SettingsData(
                gemini_model="gemini-3.8-flash",
                gemini_transcriber_model="gemini-2.5-flash-lite",
            ),
            on_save=lambda data: saved.append(data),
        )
        self.assertEqual(modal.gemini_model_var.get(), "gemini-3.8-flash")
        self.assertEqual(modal.custom_gemini_model_var.get(), "")
        self.assertEqual(modal.gemini_transcriber_model_var.get(), "gemini-2.5-flash-lite")

        # Custom model entry overrides dropdown
        modal.custom_gemini_model_var.set("gemini-custom-exp")
        modal.gemini_transcriber_model_var.set("gemini-3.1-flash-lite")
        modal._handle_save()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].gemini_model, "gemini-custom-exp")
        self.assertEqual(saved[0].gemini_transcriber_model, "gemini-3.1-flash-lite")

        # Initializing with a custom model pre-fills custom_gemini_model_var
        modal2 = self.components.SettingsModal(
            master=None,
            initial_settings=self.components.SettingsData(gemini_model="gemini-custom-exp"),
        )
        self.assertEqual(modal2.custom_gemini_model_var.get(), "gemini-custom-exp")


if __name__ == "__main__":
    unittest.main()
