"""Unit tests for backend.core (events, logging, config)."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.config import (
    AVAILABLE_CLAUDE_MODELS,
    AVAILABLE_GEMINI_MODELS,
    AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
    BUILTIN_PROMPT_PROFILES,
    DEFAULT_CLAUDE_RESPONDER_MODELS,
    DEFAULT_GEMINI_TRANSCRIBER_MODEL,
    DEFAULT_LAYOUT_RATIOS,
    DEFAULT_PHRASE_OVERLAP_RATIO,
    DEFAULT_STUDENT_CHAT_PROMPT,
    DEFAULT_STUDENT_INTERVIEW_PROMPT,
    LAYOUT_RATIO_BOUNDS,
    PHRASE_OVERLAP_MAX,
    PHRASE_OVERLAP_MIN,
    WIDGET_SCALE_MAX,
    WIDGET_SCALE_MIN,
    AppConfig,
    clamp_layout_ratio,
    clamp_phrase_overlap_ratio,
    get_runtime_base_dir,
    load_api_key,
    normalize_layout_ratios,
    normalize_prompt_profiles,
)
from backend.core.events import (
    EventBus,
    TOPIC_ALL,
    TOPIC_CHAT,
    TOPIC_LOG,
    TOPIC_STATUS,
    emit_chat_chunk,
    emit_chat_cleared,
    emit_chat_error,
    emit_chat_message,
)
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

    def test_ui_theme_normalized(self) -> None:
        self.assertEqual(AppConfig().ui_theme, "dark")
        self.assertEqual(AppConfig(ui_theme="light").ui_theme, "light")
        self.assertEqual(AppConfig(ui_theme="neon").ui_theme, "dark")
        self.assertEqual(AppConfig.from_dict({"ui_theme": " Light "}).ui_theme, "light")
        self.assertEqual(AppConfig.from_dict({"ui_theme": 5}).ui_theme, "dark")
        self.assertEqual(AppConfig.from_dict({"ui_theme": None}).to_dict()["ui_theme"], "dark")

    def test_chat_config_fields_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "chat_config.json"
            cfg = AppConfig(
                include_transcript_context=False,
                chat_system_prompt="Custom chat prompt",
                max_chat_history=12,
            )
            cfg.save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertFalse(loaded.include_transcript_context)
            self.assertEqual(loaded.chat_system_prompt, "Custom chat prompt")
            self.assertEqual(loaded.max_chat_history, 12)

    def test_gemini_model_catalog_contains_expected_models(self) -> None:
        expected = {
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-4-hydrogen",
        }
        self.assertTrue(expected.issubset(set(AVAILABLE_GEMINI_MODELS)))
        self.assertIn(DEFAULT_GEMINI_TRANSCRIBER_MODEL, AVAILABLE_GEMINI_TRANSCRIBER_MODELS)
        self.assertGreaterEqual(len(AVAILABLE_GEMINI_TRANSCRIBER_MODELS), 1)

    def test_active_responder_model_and_widget_scales_clamping_and_persistence(self) -> None:
        default_cfg = AppConfig()
        self.assertIsNone(default_cfg.active_responder_model)
        self.assertEqual(
            set(default_cfg.widget_scales.keys()),
            {"header", "toolbar", "transcript", "chat", "composer", "logs"},
        )
        self.assertTrue(all(v == 1.0 for v in default_cfg.widget_scales.values()))

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "scales_config.json"
            cfg = AppConfig(
                active_responder_model="  gemini-2.5-pro  ",
                widget_scales={
                    "header": 0.2,
                    "toolbar": 3.5,
                    "transcript": 0.85,
                    "chat": 1.45,
                    "composer": float("nan"),
                    "logs": "invalid",  # type: ignore[dict-item]
                },
            )
            self.assertEqual(cfg.active_responder_model, "gemini-2.5-pro")
            self.assertEqual(cfg.widget_scales["header"], WIDGET_SCALE_MIN)
            self.assertEqual(cfg.widget_scales["toolbar"], WIDGET_SCALE_MAX)
            self.assertEqual(cfg.widget_scales["transcript"], 0.85)
            self.assertEqual(cfg.widget_scales["chat"], 1.45)
            self.assertEqual(cfg.widget_scales["composer"], 1.0)
            self.assertEqual(cfg.widget_scales["logs"], 1.0)

            cfg.save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.active_responder_model, "gemini-2.5-pro")
            self.assertEqual(loaded.widget_scales, cfg.widget_scales)

            blank_cfg = AppConfig.from_dict({"active_responder_model": "   ", "widget_scales": {"chat": 9.9}})
            self.assertIsNone(blank_cfg.active_responder_model)
            self.assertEqual(blank_cfg.widget_scales["chat"], WIDGET_SCALE_MAX)

    def test_layout_ratios_defaults_clamping_and_persistence(self) -> None:
        default_cfg = AppConfig()
        self.assertEqual(default_cfg.layout_ratios, DEFAULT_LAYOUT_RATIOS)
        self.assertEqual(default_cfg.layout_ratios["transcript_ratio"], 0.38)
        self.assertEqual(default_cfg.layout_ratios["composer_height"], 120.0)
        self.assertEqual(default_cfg.layout_ratios["log_height"], 150.0)

        with self.assertRaises(KeyError):
            clamp_layout_ratio("unknown_key", 1.0)

        self.assertEqual(
            normalize_layout_ratios({"transcript_ratio": 0.5, "extra": 999}),
            {"transcript_ratio": 0.5, "composer_height": 120.0, "log_height": 150.0},
        )

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "layout_config.json"
            cfg = AppConfig(
                widget_scales={"chat": 1.25},
                layout_ratios={
                    "transcript_ratio": 0.01,
                    "composer_height": 999.0,
                    "log_height": float("nan"),
                },
            )
            self.assertEqual(
                cfg.layout_ratios["transcript_ratio"],
                LAYOUT_RATIO_BOUNDS["transcript_ratio"][0],
            )
            self.assertEqual(
                cfg.layout_ratios["composer_height"],
                LAYOUT_RATIO_BOUNDS["composer_height"][1],
            )
            self.assertEqual(cfg.layout_ratios["log_height"], DEFAULT_LAYOUT_RATIOS["log_height"])

            cfg.layout_ratios = {
                "transcript_ratio": 0.44,
                "composer_height": 160.0,
                "log_height": 210.0,
            }
            cfg.save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.widget_scales["chat"], 1.25)
            self.assertEqual(
                loaded.layout_ratios,
                {"transcript_ratio": 0.44, "composer_height": 160.0, "log_height": 210.0},
            )

            from_invalid = AppConfig.from_dict(
                {
                    "layout_ratios": {
                        "transcript_ratio": 2.0,
                        "composer_height": "bad",
                        "log_height": 10.0,
                    }
                }
            )
            self.assertEqual(
                from_invalid.layout_ratios,
                {
                    "transcript_ratio": LAYOUT_RATIO_BOUNDS["transcript_ratio"][1],
                    "composer_height": DEFAULT_LAYOUT_RATIOS["composer_height"],
                    "log_height": LAYOUT_RATIO_BOUNDS["log_height"][0],
                },
            )

    def test_auto_respond_defaults_false_and_preserves_explicit_true(self) -> None:
        default_cfg = AppConfig()
        self.assertFalse(default_cfg.auto_respond)

        from_empty = AppConfig.from_dict({})
        self.assertFalse(from_empty.auto_respond)

        from_true = AppConfig.from_dict({"auto_respond": True})
        self.assertTrue(from_true.auto_respond)

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "auto_respond_config.json"
            AppConfig(auto_respond=True).save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertTrue(loaded.auto_respond)

    def test_phrase_overlap_ratio_default_clamping_and_persistence(self) -> None:
        self.assertEqual(AppConfig().phrase_overlap_ratio, DEFAULT_PHRASE_OVERLAP_RATIO)
        self.assertEqual(clamp_phrase_overlap_ratio(-0.5), PHRASE_OVERLAP_MIN)
        self.assertEqual(clamp_phrase_overlap_ratio(1.2), PHRASE_OVERLAP_MAX)
        self.assertEqual(clamp_phrase_overlap_ratio(float("nan")), DEFAULT_PHRASE_OVERLAP_RATIO)
        self.assertEqual(clamp_phrase_overlap_ratio("bad"), DEFAULT_PHRASE_OVERLAP_RATIO)

        clamped_cfg = AppConfig(phrase_overlap_ratio=0.95)
        self.assertEqual(clamped_cfg.phrase_overlap_ratio, PHRASE_OVERLAP_MAX)

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "overlap_config.json"
            AppConfig(phrase_overlap_ratio=0.35).save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.phrase_overlap_ratio, 0.35)

            over_cfg = AppConfig.from_dict({"phrase_overlap_ratio": 2.0})
            self.assertEqual(over_cfg.phrase_overlap_ratio, PHRASE_OVERLAP_MAX)

    def test_remote_ssh_dir_default_and_persistence(self) -> None:
        self.assertEqual(AppConfig().remote_ssh_dir, "")
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "remote_ssh_dir.json"
            AppConfig(remote_ssh_dir="E:\\prompter-remote").save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.remote_ssh_dir, "E:\\prompter-remote")

            from_dict = AppConfig.from_dict({"remote_ssh_dir": "/opt/prompter-remote"})
            self.assertEqual(from_dict.remote_ssh_dir, "/opt/prompter-remote")

    def test_get_runtime_base_dir_frozen_and_source(self) -> None:
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(get_runtime_base_dir(), Path.cwd())

        with tempfile.TemporaryDirectory() as tmp:
            exe_path = Path(tmp) / "Prompter.exe"
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(exe_path)),
            ):
                self.assertEqual(get_runtime_base_dir(), Path(tmp).resolve())

    def test_load_api_key_default_dirs_exclude_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cwd_dir = Path(tmp)
            (cwd_dir / "keys.py").write_text('CWD_ONLY_KEY = "from-cwd"\n', encoding="utf-8")
            with (
                patch.object(sys, "frozen", False, create=True),
                patch("backend.core.config.Path.cwd", return_value=cwd_dir),
            ):
                self.assertIsNone(load_api_key("CWD_ONLY_KEY"))

    def test_config_save_is_atomic_and_load_recovers_corrupt_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            AppConfig(max_chat_history=7).save(path)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["config.json"])
            self.assertEqual(AppConfig.load(path).max_chat_history, 7)

            with patch("backend.core.config.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    AppConfig(max_chat_history=9).save(path)
            self.assertEqual(AppConfig.load(path).max_chat_history, 7)
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["config.json"])

            path.write_text("{not json", encoding="utf-8")
            self.assertEqual(AppConfig.load(path).max_chat_history, AppConfig().max_chat_history)
            self.assertFalse(path.exists())
            self.assertEqual(len(list(Path(tmp).glob("config.json.corrupt-*"))), 1)

            path.write_bytes(b"\xff\xfe\x00bad")
            AppConfig.load(path)
            self.assertFalse(path.exists())

    def test_load_api_key_prefers_executable_dir_when_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe_dir = Path(tmp) / "exe_dir"
            cwd_dir = Path(tmp) / "cwd_dir"
            exe_dir.mkdir()
            cwd_dir.mkdir()
            (cwd_dir / "keys.py").write_text('FROZEN_TEST_KEY = "from-cwd"\n', encoding="utf-8")

            exe_path = exe_dir / "Prompter.exe"
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(exe_path)),
                patch("backend.core.config.Path.cwd", return_value=cwd_dir),
            ):
                # The working directory is never searched
                self.assertIsNone(load_api_key("FROZEN_TEST_KEY"))

                # keys.py next to Prompter.exe is found
                (exe_dir / "keys.py").write_text('FROZEN_TEST_KEY = "from-exe"\n', encoding="utf-8")
                self.assertEqual(load_api_key("FROZEN_TEST_KEY"), "from-exe")

    def test_prompt_profiles_builtin_defaults_and_old_config_loading(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.active_prompt_profile_id, "technical-interview")
        ids = [p["id"] for p in cfg.prompt_profiles]
        self.assertEqual(ids, ["technical-interview", "student"])
        self.assertEqual(cfg.prompt_profiles[0]["name"], "Технічна співбесіда")
        self.assertTrue(cfg.prompt_profiles[0]["is_builtin"])
        self.assertEqual(cfg.prompt_profiles[1]["name"], "Студент / Навчання")
        self.assertTrue(cfg.prompt_profiles[1]["is_builtin"])
        self.assertEqual(cfg.prompt_profiles[1]["interview_system_prompt"], DEFAULT_STUDENT_INTERVIEW_PROMPT)
        self.assertEqual(cfg.prompt_profiles[1]["chat_system_prompt"], DEFAULT_STUDENT_CHAT_PROMPT)
        self.assertEqual(len(BUILTIN_PROMPT_PROFILES), 2)

        # Older config.json without prompt_profiles or active_prompt_profile_id
        with tempfile.TemporaryDirectory() as tmp:
            old_cfg_path = Path(tmp) / "old_config.json"
            old_cfg_path.write_text('{"interview_system_prompt": "Legacy custom prompt"}', encoding="utf-8")
            loaded = AppConfig.load(old_cfg_path)
            self.assertEqual(loaded.active_prompt_profile_id, "technical-interview")
            self.assertEqual([p["id"] for p in loaded.prompt_profiles], ["technical-interview", "student"])
            self.assertEqual(loaded.interview_system_prompt, "Legacy custom prompt")

        # Unknown active_prompt_profile_id falls back to technical-interview
        fallback_cfg = AppConfig.from_dict({"active_prompt_profile_id": "non-existent"})
        self.assertEqual(fallback_cfg.active_prompt_profile_id, "technical-interview")

    def test_prompt_profiles_custom_creation_and_persistence(self) -> None:
        raw_profiles = [
            {
                "id": "student",
                "name": "Студент / Навчання",
                "description": "Edited description",
                "interview_system_prompt": "Edited student interview",
                "chat_system_prompt": "Edited student chat",
                "is_builtin": False,  # built-in flag must stay True
            },
            {
                "id": "english-tutor",
                "name": "English Tutor",
                "description": "Practice English speaking",
                "interview_system_prompt": "Help with English",
                "chat_system_prompt": "Tutor English",
                "is_builtin": False,
            },
        ]
        normalized = normalize_prompt_profiles(raw_profiles)
        self.assertEqual([p["id"] for p in normalized], ["technical-interview", "student", "english-tutor"])
        self.assertTrue(normalized[1]["is_builtin"])
        self.assertEqual(normalized[1]["interview_system_prompt"], "Edited student interview")
        self.assertFalse(normalized[2]["is_builtin"])

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "profiles_config.json"
            cfg = AppConfig(
                active_prompt_profile_id="english-tutor",
                prompt_profiles=normalized,
            )
            cfg.save(cfg_path)
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.active_prompt_profile_id, "english-tutor")
            self.assertEqual([p["id"] for p in loaded.prompt_profiles], ["technical-interview", "student", "english-tutor"])
            self.assertEqual(loaded.get_prompt_profile()["name"], "English Tutor")

    def test_api_keys_responder_provider_and_claude_models_normalization_and_persistence(self) -> None:
        self.assertIn("claude-sonnet-4-5", AVAILABLE_CLAUDE_MODELS)
        self.assertEqual(DEFAULT_CLAUDE_RESPONDER_MODELS[0], "claude-sonnet-4-5")

        default_cfg = AppConfig()
        self.assertEqual(default_cfg.gemini_api_key, "")
        self.assertEqual(default_cfg.openai_api_key, "")
        self.assertEqual(default_cfg.anthropic_api_key, "")
        self.assertEqual(default_cfg.responder_provider, "gemini")
        self.assertEqual(default_cfg.claude_responder_models, DEFAULT_CLAUDE_RESPONDER_MODELS)

        normalized_cfg = AppConfig.from_dict(
            {
                "gemini_api_key": "  gem-key  ",
                "openai_api_key": "  oai-key ",
                "anthropic_api_key": "  ant-key  ",
                "responder_provider": "  CLAUDE ",
                "claude_responder_models": [" claude-opus-4-1 ", "", "claude-haiku-4-5"],
            }
        )
        self.assertEqual(normalized_cfg.gemini_api_key, "gem-key")
        self.assertEqual(normalized_cfg.openai_api_key, "oai-key")
        self.assertEqual(normalized_cfg.anthropic_api_key, "ant-key")
        self.assertEqual(normalized_cfg.responder_provider, "claude")
        self.assertEqual(
            normalized_cfg.claude_responder_models,
            ("claude-opus-4-1", "claude-haiku-4-5"),
        )

        invalid_cfg = AppConfig.from_dict(
            {
                "responder_provider": "unknown-provider",
                "claude_responder_models": ["  "],
            }
        )
        self.assertEqual(invalid_cfg.responder_provider, "gemini")
        self.assertEqual(invalid_cfg.claude_responder_models, DEFAULT_CLAUDE_RESPONDER_MODELS)

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "claude_config.json"
            normalized_cfg.save(cfg_path)
            reloaded = AppConfig.load(cfg_path)
            self.assertEqual(reloaded.gemini_api_key, "gem-key")
            self.assertEqual(reloaded.openai_api_key, "oai-key")
            self.assertEqual(reloaded.anthropic_api_key, "ant-key")
            self.assertEqual(reloaded.responder_provider, "claude")
            self.assertEqual(
                reloaded.claude_responder_models,
                ("claude-opus-4-1", "claude-haiku-4-5"),
            )


class TestChatEvents(unittest.TestCase):
    def test_chat_event_helpers_publish_and_handle_none_bus(self) -> None:
        self.assertIsNone(emit_chat_message(None, "user", "hi"))
        self.assertIsNone(emit_chat_chunk(None, "hello", "m1"))
        self.assertIsNone(emit_chat_error(None, "boom"))
        self.assertIsNone(emit_chat_cleared(None))

        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_CHAT, events.append)

        emit_chat_message(bus, "user", "Що таке GIL?", message_id="msg-1")
        emit_chat_chunk(bus, "GIL це", "m1", ttft_seconds=0.2, is_final=False, message_id="msg-2")
        emit_chat_chunk(
            bus,
            "GIL це блокування",
            "m1",
            ttft_seconds=0.2,
            is_final=True,
            cancelled=False,
            message_id="msg-2",
            elapsed_seconds=0.8,
        )
        emit_chat_error(bus, "timeout", message_id="msg-3")
        emit_chat_cleared(bus)

        self.assertEqual(len(events), 5)
        self.assertEqual([e.payload["type"] for e in events], ["message", "chunk", "chunk", "error", "cleared"])
        self.assertEqual(events[0].payload["role"], "user")
        self.assertEqual(events[2].payload["elapsed_seconds"], 0.8)


if __name__ == "__main__":
    unittest.main()
