"""Unit tests for backend.session (store and exporter)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.events import EventBus, TOPIC_SESSION
from backend.session import ChatMessage, SessionStore, export_json, export_markdown, export_session, export_text


class TestSessionStoreAndExporter(unittest.TestCase):
    def test_store_add_save_load_and_list(self) -> None:
        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_SESSION, events.append)

        store = SessionStore(event_bus=bus)
        ts = datetime(2026, 11, 20, 10, 15, 30, tzinfo=timezone.utc)
        store.add_transcript("Співрозмовник", "Розкажіть про GIL", timestamp=ts)
        store.add_response("GIL — це глобальне блокування інтерпретатора.", "gemini-3.5-flash-lite", ttft_seconds=0.4, elapsed_seconds=1.1, timestamp=ts)

        self.assertEqual(len(events), 2)

        with tempfile.TemporaryDirectory() as tmp:
            saved_path = store.save(Path(tmp))
            self.assertTrue(saved_path.is_file())

            sessions = SessionStore.list_sessions(tmp)
            self.assertEqual(sessions, [saved_path])

            loaded = SessionStore.load(saved_path)
            snap = loaded.snapshot()
            self.assertEqual(snap.session_id, store.session_id)
            self.assertEqual(len(snap.transcripts), 1)
            self.assertEqual(len(snap.responses), 1)
            self.assertEqual(snap.transcripts[0].text, "Розкажіть про GIL")

        store.clear()
        self.assertEqual(len(store.snapshot().transcripts), 0)

    def test_exporters(self) -> None:
        store = SessionStore()
        ts = datetime(2026, 11, 20, 10, 15, 30, tzinfo=timezone.utc)
        store.add_transcript("Ви", "Дякую!", timestamp=ts)
        store.add_response("Коротка відповідь", "gemini-4-hydrogen", timestamp=ts)
        snap = store.snapshot()

        md = export_markdown(snap)
        self.assertIn("# Сесія", md)
        self.assertIn("**[10:15:30] Ви:** Дякую!", md)
        self.assertIn("Коротка відповідь", md)

        txt = export_text(snap)
        self.assertIn("[10:15:30] Ви: Дякую!", txt)
        self.assertIn("Коротка відповідь", txt)

        js = export_json(snap)
        parsed = json.loads(js)
        self.assertEqual(parsed["session_id"], snap.session_id)

        with tempfile.TemporaryDirectory() as tmp:
            out_md = export_session(snap, Path(tmp) / "report.md")
            self.assertTrue(out_md.is_file())
            with self.assertRaises(ValueError):
                export_session(snap, Path(tmp) / "report.csv")

    def test_chat_messages_store_clear_and_export(self) -> None:
        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_SESSION, events.append)

        store = SessionStore(event_bus=bus)
        ts = datetime(2026, 11, 20, 11, 0, 0, tzinfo=timezone.utc)
        store.add_transcript("Співрозмовник", "Що таке SVD?", timestamp=ts)

        u_msg = store.add_chat_message("user", "Поясни SVD формулою", message_id="u1", timestamp=ts)
        a_msg = store.add_chat_message(
            "assistant",
            "$$A = U \\Sigma V^T$$",
            model_name="gemini-3.5-flash-lite",
            ttft_seconds=0.3,
            elapsed_seconds=0.9,
            cancelled=False,
            message_id="a1",
            timestamp=ts,
        )
        self.assertIsInstance(u_msg, ChatMessage)
        self.assertEqual(a_msg.model_name, "gemini-3.5-flash-lite")

        with tempfile.TemporaryDirectory() as tmp:
            saved_path = store.save(Path(tmp))
            loaded = SessionStore.load(saved_path)
            loaded_snap = loaded.snapshot()
            self.assertEqual(len(loaded_snap.chat_messages), 2)
            self.assertEqual(loaded_snap.chat_messages[0].text, "Поясни SVD формулою")
            self.assertEqual(loaded_snap.chat_messages[1].text, "$$A = U \\Sigma V^T$$")

        snap = store.snapshot()
        md = export_markdown(snap)
        self.assertIn("## AI Чат", md)
        self.assertIn("### [11:00:00] Користувач", md)
        self.assertIn("### [11:00:00] Асистент (gemini-3.5-flash-lite)", md)
        self.assertIn("$$A = U \\Sigma V^T$$", md)

        txt = export_text(snap)
        self.assertIn("AI ЧАТ:", txt)
        self.assertIn("Поясни SVD формулою", txt)

        parsed = json.loads(export_json(snap))
        self.assertEqual(len(parsed["chat_messages"]), 2)
        self.assertEqual(parsed["chat_messages"][1]["message_id"], "a1")

        # clear_chat clears only chat_messages, preserving transcripts
        store.clear_chat()
        after_clear = store.snapshot()
        self.assertEqual(len(after_clear.chat_messages), 0)
        self.assertEqual(len(after_clear.transcripts), 1)
        self.assertEqual(events[-1].payload["type"], "chat_cleared")

    def test_replace_last_transcript_and_clear_transcripts(self) -> None:
        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_SESSION, events.append)

        store = SessionStore(event_bus=bus)
        store.add_chat_message("user", "Питання")
        store.add_transcript("Співрозмовник", "Привіт")
        store.add_transcript("Співрозмовник", "Привіт, як справи?", replace_last=True)

        snap = store.snapshot()
        self.assertEqual(len(snap.transcripts), 1)
        self.assertEqual(snap.transcripts[0].text, "Привіт, як справи?")
        self.assertEqual(events[-1].payload["type"], "transcript_updated")

        # Different speaker appends even with replace_last=True
        store.add_transcript("Ви", "Добре", replace_last=True)
        self.assertEqual(len(store.snapshot().transcripts), 2)
        self.assertEqual(events[-1].payload["type"], "transcript_added")

        # clear_transcripts clears transcripts while preserving chat_messages
        store.clear_transcripts()
        after_clear = store.snapshot()
        self.assertEqual(len(after_clear.transcripts), 0)
        self.assertEqual(len(after_clear.chat_messages), 1)
        self.assertEqual(events[-1].payload["type"], "transcript_cleared")


if __name__ == "__main__":
    unittest.main()
