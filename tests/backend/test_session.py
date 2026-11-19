"""Unit tests for backend.session (store and exporter)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from backend.core.events import EventBus, TOPIC_SESSION
from backend.session import SessionStore, export_json, export_markdown, export_session, export_text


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


if __name__ == "__main__":
    unittest.main()
