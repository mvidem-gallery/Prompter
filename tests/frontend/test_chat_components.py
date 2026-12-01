"""Unit tests for ChatPane, ChatComposer, and upgraded T-009 instrument components."""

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

from ui.rendering.formula_renderer import FormulaRenderer, RenderedFormula


def _build_rich_fake_ctk() -> types.ModuleType:
    """Create a headless fake customtkinter module supporting T-009 widgets."""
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


def _walk_widgets(root) -> list:
    found = [root]
    for child in getattr(root, "children", []):
        found.extend(_walk_widgets(child))
    return found


class ChatComponentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._fake_ctk = _build_rich_fake_ctk()
        cls._patcher = patch.dict(sys.modules, {"customtkinter": cls._fake_ctk})
        cls._patcher.start()
        import ui.components as components
        import ui.components.chat_composer as chat_composer
        import ui.components.chat_pane as chat_pane
        import ui.components.status_footer as status_footer
        import ui.components.settings_modal as settings_modal
        import ui.components.transcript_pane as transcript_pane

        cls.components = importlib.reload(components)
        cls.chat_pane = importlib.reload(chat_pane)
        cls.chat_composer = importlib.reload(chat_composer)
        cls.status_footer = importlib.reload(status_footer)
        cls.settings_modal = importlib.reload(settings_modal)
        cls.transcript_pane = importlib.reload(transcript_pane)

    @classmethod
    def tearDownClass(cls):
        cls._patcher.stop()

    def test_chat_pane_streaming_formulas_code_and_actions(self):
        copied_messages: list[str] = []
        copied_code: list[str] = []
        regenerated: list[str] = []
        new_chat_calls: list[bool] = []

        renderer = FormulaRenderer()
        with patch.object(
            renderer,
            "render",
            side_effect=lambda latex, display_mode=False: RenderedFormula(
                latex=latex,
                display_mode=display_mode,
                ctk_image=f"img:{latex}",
                fallback_text=f"${latex}$",
            ),
        ) as render_mock:
            pane = self.chat_pane.ChatPane(
                master=None,
                formula_renderer=renderer,
                on_copy_message=copied_messages.append,
                on_copy_code=copied_code.append,
                on_regenerate=regenerated.append,
                on_new_chat=lambda: new_chat_calls.append(True),
            )

            user_msg = pane.add_user_message("Explain Euler identity", message_id="u1")
            self.assertEqual(user_msg.role, "user")

            asst_msg = pane.begin_assistant_message(message_id="a1")
            self.assertTrue(asst_msg.is_streaming)
            self.assertIn("генерує", pane.streaming_label.cget("text"))

            pane.append_assistant_chunk("Here is $e^{i\\pi}+1=0$.\n```python\nprint('hi')\n```")
            pane.finish_streaming(message_id="a1")

            self.assertFalse(asst_msg.is_streaming)
            self.assertEqual(pane.streaming_label.cget("text"), "")
            self.assertGreaterEqual(render_mock.call_count, 1)
            self.assertIn("Euler", pane.get_messages()[0].content)
            self.assertIn("print('hi')", pane.get_last_assistant_text())

            # Trigger copy code, copy message, and regenerate buttons
            widgets = _walk_widgets(pane)
            copy_code_btns = [w for w in widgets if w.config.get("text") == "Копіювати код"]
            self.assertEqual(len(copy_code_btns), 1)
            copy_code_btns[0].config["command"]()
            self.assertEqual(copied_code, ["print('hi')"])

            copy_msg_btns = [w for w in widgets if w.config.get("text") == "Копіювати"]
            self.assertEqual(len(copy_msg_btns), 1)
            copy_msg_btns[0].config["command"]()
            self.assertEqual(len(copied_messages), 1)

            regen_btns = [w for w in widgets if w.config.get("text") == "Оновити"]
            self.assertEqual(len(regen_btns), 1)
            regen_btns[0].config["command"]()
            self.assertEqual(regenerated, ["a1"])

            pane.new_chat_button.config["command"]()
            self.assertEqual(new_chat_calls, [True])

            pane.clear()
            self.assertEqual(pane.get_messages(), [])
            self.assertEqual(pane.get_last_assistant_text(), "")

    def test_chat_composer_send_stop_shortcuts_chips_and_context_toggle(self):
        sent: list[str] = []
        stopped: list[bool] = []
        quick_actions: list[str] = []
        context_states: list[bool] = []

        composer = self.chat_composer.ChatComposer(
            master=None,
            use_transcript_context=True,
            on_send=sent.append,
            on_stop=lambda: stopped.append(True),
            on_quick_action=lambda chip: quick_actions.append(chip.key),
            on_context_toggle=context_states.append,
        )

        # Empty submit does nothing
        self.assertFalse(composer.submit())
        self.assertEqual(sent, [])

        # Enter key sends and returns "break"
        composer.set_text("Hello Gemini")
        result = composer.handle_return_key()
        self.assertEqual(result, "break")
        self.assertEqual(sent, ["Hello Gemini"])
        self.assertEqual(composer.get_text(), "")

        # Shift+Enter allows newline
        self.assertIsNone(composer.handle_shift_return_key())

        # Streaming mode switches button to Stop and blocks submit
        composer.set_streaming(True)
        self.assertTrue(composer.is_streaming())
        self.assertEqual(composer.action_button.cget("text"), "Зупинити")
        composer.set_text("Blocked while streaming")
        self.assertFalse(composer.submit())
        composer.action_button.config["command"]()
        self.assertEqual(stopped, [True])

        composer.set_streaming(False)
        self.assertEqual(composer.action_button.cget("text"), "Надіслати")

        # Quick-action chips
        self.assertEqual(
            set(composer.chip_buttons.keys()),
            {"explain", "formula", "code", "summarize"},
        )
        composer.chip_buttons["formula"].config["command"]()
        self.assertEqual(quick_actions, ["formula"])

        # Context toggle
        self.assertTrue(composer.is_context_enabled())
        composer.use_context_var.set(False)
        composer._handle_context_toggle()
        self.assertEqual(context_states, [False])

    def test_footer_audio_activity_and_transcript_filter_and_settings(self):
        # Audio activity indicator
        hb = self.status_footer.StatusFooter(master=None)
        self.assertIn("Тиша", hb.audio_activity_label.cget("text"))
        hb.set_audio_activity(True, 0.8)
        self.assertIn("80%", hb.audio_activity_label.cget("text"))
        hb.set_audio_activity(False, 0.0)
        self.assertIn("Тиша", hb.audio_activity_label.cget("text"))

        # Transcript search/filter
        tp = self.transcript_pane.TranscriptPane(
            master=None,
            initial_text="Python async await\nDocker compose\nPython typing",
        )
        filtered = tp.set_filter("python")
        self.assertEqual(filtered, "Python async await\nPython typing")
        self.assertIn("Docker compose", tp.get_text())
        tp.clear_filter()
        self.assertIn("Docker compose", tp.get_filtered_text())

        # SettingsData chat/context validation & SettingsModal round-trip
        sd = self.settings_modal.SettingsData.from_dict(
            {
                "include_transcript_context": False,
                "chat_system_prompt": "Be concise",
                "max_chat_history": 999,
            }
        )
        self.assertFalse(sd.include_transcript_context)
        self.assertEqual(sd.chat_system_prompt, "Be concise")
        self.assertEqual(sd.max_chat_history, 100)

        saved: list = []
        modal = self.settings_modal.SettingsModal(
            master=None,
            initial_settings=sd,
            on_save=saved.append,
        )
        modal._handle_save()
        self.assertEqual(len(saved), 1)
        self.assertFalse(saved[0].include_transcript_context)
        self.assertEqual(saved[0].chat_system_prompt, "Be concise")
        self.assertEqual(saved[0].max_chat_history, 100)


if __name__ == "__main__":
    unittest.main()
