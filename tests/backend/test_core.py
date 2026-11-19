"""Unit tests for backend.core (events, logging, config)."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from backend.core.config import AppConfig, load_api_key
from backend.core.events import EventBus, TOPIC_ALL, TOPIC_LOG, TOPIC_STATUS
from backend.core.logging import LogManager


class TestEventBus(unittest.TestCase):
    def test_publish_subscribe_and_unsubscribe(self) -> None:
        bus = EventBus()
        received = []
        unsub = bus.subscribe("demo", received.append)

        bus.publish("demo", {"value": 1})
        unsub()
        bus.publish("demo", {"value": 2})

        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].topic, "demo")
        self.assertEqual(received[0].payload["value"], 1)
        self.assertEqual(received[0].seq, 1)

    def test_wildcard_and_error_isolation(self) -> None:
        bus = EventBus()
        seen = []

        def broken_handler(_event) -> None:
            raise RuntimeError("boom")

        bus.subscribe("t1", broken_handler)
        bus.subscribe("t1", lambda e: seen.append(("t1", e.payload["x"])))
        bus.subscribe(TOPIC_ALL, lambda e: seen.append(("all", e.payload["x"])))

        bus.publish("t1", x=42)
        self.assertEqual(seen, [("t1", 42), ("all", 42)])

    def test_thread_safe_concurrent_publish(self) -> None:
        bus = EventBus()
        count = 0
        lock = threading.Lock()

        def handler(_event) -> None:
            nonlocal count
            with lock:
                count += 1

        bus.subscribe("ping", handler)
        threads = [
            threading.Thread(target=lambda: [bus.publish("ping") for _ in range(50)])
            for _ in range(4)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(count, 200)


class TestLogManager(unittest.TestCase):
    def test_logs_and_statuses_emit_events(self) -> None:
        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_LOG, events.append)
        bus.subscribe(TOPIC_STATUS, events.append)

        logs = LogManager(event_bus=bus, emit_to_stdlib=False)
        entry = logs.log_info("Audio", "Started")
        logs.log_warn("Audio", "Low volume")
        logs.set_status("audio", "Ready", "ok")

        items, seq = logs.get_logs_since(0)
        self.assertEqual(len(items), 2)
        self.assertEqual(seq, 2)
        self.assertIn("[Audio] Started", entry.formatted)

        statuses = logs.get_statuses()
        self.assertEqual(statuses["audio"], {"text": "Ready", "kind": "ok"})
        self.assertEqual(len(events), 3)

        logs.clear_logs()
        self.assertEqual(logs.get_all_logs_text(), "")


class TestAppConfig(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "nested" / "config.json"
            cfg = AppConfig(
                transcription_mode="gemini",
                whisper_model_size="medium",
                response_interval=2.5,
                mic_enabled=True,
                gemini_responder_models=("gemini-3.5-flash-lite", "gemini-4-hydrogen"),
            )
            cfg.save(cfg_path)

            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.transcription_mode, "gemini")
            self.assertEqual(loaded.whisper_model_size, "medium")
            self.assertEqual(loaded.response_interval, 2.5)
            self.assertTrue(loaded.mic_enabled)
            self.assertEqual(
                loaded.gemini_responder_models,
                ("gemini-3.5-flash-lite", "gemini-4-hydrogen"),
            )

    def test_load_missing_and_unknown_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            self.assertEqual(AppConfig.load(missing), AppConfig())

            partial = Path(tmp) / "partial.json"
            partial.write_text('{"transcription_mode": "openai", "unknown_key": 123}', encoding="utf-8")
            loaded = AppConfig.load(partial)
            self.assertEqual(loaded.transcription_mode, "openai")
            self.assertEqual(loaded.whisper_model_size, "small")

    def test_load_api_key_from_file_and_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            keys_file = Path(tmp) / "keys.py"
            keys_file.write_text('GEMINI_API_KEY = "from-file"\n', encoding="utf-8")
            self.assertEqual(
                load_api_key("GEMINI_API_KEY", "GEMINI_API_KEY", search_dirs=[Path(tmp)]),
                "from-file",
            )

        with patch.dict(os.environ, {"OPENAI_API_KEY": "from-env"}, clear=False):
            with tempfile.TemporaryDirectory() as empty_tmp:
                self.assertEqual(
                    load_api_key("OPENAI_API_KEY", "OPENAI_API_KEY", search_dirs=[Path(empty_tmp)]),
                    "from-env",
                )


if __name__ == "__main__":
    unittest.main()
