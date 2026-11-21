"""Unit tests for backend.audio (devices, recorder, transcriber)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import queue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.audio.devices import (
    find_default_speaker_loopback,
    list_input_devices,
    list_loopback_devices,
)
from backend.audio.recorder import BaseRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import (
    AudioTranscriber,
    MIC_SPEAKER_LABEL,
    REMOTE_SPEAKER_LABEL,
    stitch_overlapping_text,
)
from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager


class _FakePyAudioSession:
    def __init__(self, devices, loopbacks, default_output_index=0) -> None:
        self._devices = devices
        self._loopbacks = loopbacks
        self._default_output_index = default_output_index

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def get_device_count(self) -> int:
        return len(self._devices)

    def get_device_info_by_index(self, idx: int):
        return self._devices[idx]

    def get_host_api_info_by_type(self, _api_type):
        return {"defaultOutputDevice": self._default_output_index}

    def get_loopback_device_info_generator(self):
        return iter(self._loopbacks)


def _fake_pyaudio_module(devices, loopbacks, default_output_index=0):
    return SimpleNamespace(
        paWASAPI=13,
        paInt16=8,
        get_sample_size=lambda _fmt: 2,
        PyAudio=lambda: _FakePyAudioSession(devices, loopbacks, default_output_index),
    )


class _DummySource:
    SAMPLE_RATE = 16000
    SAMPLE_WIDTH = 2
    channels = 1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestAudioDevices(unittest.TestCase):
    def test_list_and_find_loopback(self) -> None:
        devices = [
            {"index": 0, "name": "Speakers (Realtek)", "maxInputChannels": 0, "maxOutputChannels": 2, "defaultSampleRate": 48000, "isLoopbackDevice": False},
            {"index": 1, "name": "Microphone (USB)", "maxInputChannels": 1, "maxOutputChannels": 0, "defaultSampleRate": 16000, "isLoopbackDevice": False},
        ]
        loopbacks = [
            {"index": 2, "name": "Speakers (Realtek) [Loopback]", "maxInputChannels": 2, "maxOutputChannels": 0, "defaultSampleRate": 48000, "isLoopbackDevice": True},
        ]
        pa = _fake_pyaudio_module(devices, loopbacks, default_output_index=0)

        inputs = list_input_devices(pyaudio_module=pa)
        self.assertEqual(len(inputs), 1)
        self.assertEqual(inputs[0].name, "Microphone (USB)")

        lbs = list_loopback_devices(pyaudio_module=pa)
        self.assertEqual(len(lbs), 1)
        self.assertTrue(lbs[0].is_loopback)

        found = find_default_speaker_loopback(pyaudio_module=pa)
        self.assertEqual(found.index, 2)
        self.assertEqual(found.sample_rate, 48000)

    def test_find_loopback_missing_raises(self) -> None:
        devices = [
            {"index": 0, "name": "Speakers (Realtek)", "maxInputChannels": 0, "maxOutputChannels": 2, "defaultSampleRate": 48000, "isLoopbackDevice": False},
        ]
        pa = _fake_pyaudio_module(devices, [], default_output_index=0)
        with self.assertRaises(RuntimeError):
            find_default_speaker_loopback(pyaudio_module=pa)


class TestAudioRecorder(unittest.TestCase):
    def test_base_recorder_pushes_audio_and_stops(self) -> None:
        stop_fn = MagicMock()
        recognizer = MagicMock()

        def fake_listen(_source, callback, phrase_time_limit=None):
            callback(None, SimpleNamespace(get_raw_data=lambda: b"pcm-bytes"))
            return stop_fn

        recognizer.listen_in_background.side_effect = fake_listen

        q: queue.Queue = queue.Queue()
        rec = BaseRecorder(source=_DummySource(), recognizer=recognizer, log_manager=LogManager(emit_to_stdlib=False))
        rec.record_into_queue(q)
        data, ts = q.get_nowait()
        self.assertEqual(data, b"pcm-bytes")
        self.assertIsInstance(ts, datetime)

        rec.stop()
        stop_fn.assert_called_once_with(wait_for_stop=False)

    def test_default_speaker_recorder_wires_sr_microphone(self) -> None:
        devices = [
            {"index": 0, "name": "Speakers", "maxInputChannels": 0, "maxOutputChannels": 2, "defaultSampleRate": 48000, "isLoopbackDevice": False},
        ]
        loopbacks = [
            {"index": 5, "name": "Speakers [Loopback]", "maxInputChannels": 2, "maxOutputChannels": 0, "defaultSampleRate": 48000, "isLoopbackDevice": True},
        ]
        pa = _fake_pyaudio_module(devices, loopbacks, default_output_index=0)
        fake_sr = SimpleNamespace(
            Microphone=lambda **_kw: _DummySource(),
            Recognizer=lambda: MagicMock(),
        )

        rec = DefaultSpeakerRecorder(
            log_manager=LogManager(emit_to_stdlib=False),
            pyaudio_module=pa,
            sr_module=fake_sr,
        )
        self.assertEqual(rec.device_name, "Speakers [Loopback]")


class TestAudioTranscriber(unittest.TestCase):
    def test_process_pending_merges_and_publishes(self) -> None:
        model = MagicMock()
        model.transcribe_pcm.side_effect = ["Привіт", "Як справи?"]

        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_TRANSCRIPT, events.append)

        cfg = AppConfig(phrase_timeout=2.0, max_phrases=5)
        transcriber = AudioTranscriber(
            mic_source=_DummySource(),
            speaker_source=_DummySource(),
            model=model,
            config=cfg,
            log_manager=LogManager(event_bus=bus, emit_to_stdlib=False),
            event_bus=bus,
        )

        t0 = datetime(2026, 11, 20, 12, 0, 0, tzinfo=timezone.utc)
        t1 = t0 + timedelta(seconds=1)
        mic_q: queue.Queue = queue.Queue()
        spk_q: queue.Queue = queue.Queue()
        mic_q.put((b"\x01\x00" * 100, t0))
        spk_q.put((b"\x02\x00" * 100, t1))

        changed = transcriber.process_pending(spk_q, mic_queue=mic_q)
        self.assertTrue(changed)
        self.assertTrue(transcriber.transcript_changed_event.is_set())

        chronological = transcriber.get_chronological_transcript()
        self.assertLess(
            chronological.index(f"{MIC_SPEAKER_LABEL}: [Привіт]"),
            chronological.index(f"{REMOTE_SPEAKER_LABEL}: [Як справи?]"),
        )

        newest_first = transcriber.get_transcript()
        self.assertLess(
            newest_first.index(f"{REMOTE_SPEAKER_LABEL}: [Як справи?]"),
            newest_first.index(f"{MIC_SPEAKER_LABEL}: [Привіт]"),
        )
        self.assertEqual(len(events), 1)

        transcriber.set_paused(True)
        self.assertTrue(transcriber.paused)
        transcriber.clear_transcript_data()
        self.assertEqual(transcriber.get_transcript(), "")

    def test_stitch_overlapping_text_variants(self) -> None:
        self.assertEqual(stitch_overlapping_text("", "Привіт світ"), "Привіт світ")
        self.assertEqual(stitch_overlapping_text("Привіт світ", ""), "")
        self.assertEqual(
            stitch_overlapping_text(
                "Привіт, як твої справи сьогодні?",
                "твої справи сьогодні? У мене все добре.",
            ),
            "У мене все добре.",
        )
        self.assertEqual(
            stitch_overlapping_text("Ми говоримо про швидкість", "Ми говоримо про швидкість"),
            "",
        )
        self.assertEqual(
            stitch_overlapping_text("Перше речення", "Зовсім інший текст"),
            "Зовсім інший текст",
        )
        self.assertEqual(
            stitch_overlapping_text(
                "We need to optimize the back",
                "optimize the backend pipeline now",
            ),
            "backend pipeline now",
        )
        self.assertEqual(
            stitch_overlapping_text(
                "We need to optimize the backend",
                "mize the backend pipeline now",
            ),
            "pipeline now",
        )

    def test_rollover_retains_frame_aligned_50pct_audio_and_stitches_text(self) -> None:
        class _StereoSource:
            SAMPLE_RATE = 10
            SAMPLE_WIDTH = 2
            channels = 2  # frame_size = 4 bytes; max_bytes for 1s = 40 bytes

        model = MagicMock()
        model.transcribe_pcm.side_effect = [
            "один два три чотири",
            "три чотири п'ять шість",
            "три чотири п'ять шість сім",
            "три чотири після паузи",
        ]

        cfg = AppConfig(
            phrase_timeout=2.0,
            max_phrase_seconds=1,
            phrase_overlap_ratio=0.5,
            max_phrases=10,
        )
        transcriber = AudioTranscriber(
            mic_source=None,
            speaker_source=_StereoSource(),
            model=model,
            config=cfg,
            log_manager=LogManager(emit_to_stdlib=False),
        )

        t0 = datetime(2026, 11, 21, 12, 0, 0, tzinfo=timezone.utc)
        spk_q: queue.Queue = queue.Queue()

        # Chunk 1: 44 bytes (>= max_bytes=40), 11 stereo frames of 4 bytes each.
        chunk1 = b"".join(bytes([i]) * 4 for i in range(1, 12))
        spk_q.put((chunk1, t0))
        self.assertTrue(transcriber.process_pending(spk_q))

        # Chunk 2 (within phrase_timeout): triggers max_bytes roll-over.
        # 50% of 44 = 22 -> frame-aligned down to 20 bytes (5 frames: frames 7..11).
        chunk2 = b"\xaa\xaa\xaa\xaa"
        spk_q.put((chunk2, t0 + timedelta(seconds=1)))
        self.assertTrue(transcriber.process_pending(spk_q))

        retained_plus_new = model.transcribe_pcm.call_args_list[1].args[0]
        expected_overlap = chunk1[-20:]
        self.assertEqual(len(expected_overlap) % 4, 0)
        self.assertEqual(retained_plus_new, expected_overlap + chunk2)

        # Chunk 3 (no roll-over, same window): updates window 2 entry cleanly.
        chunk3 = b"\xbb\xbb\xbb\xbb"
        spk_q.put((chunk3, t0 + timedelta(seconds=1, milliseconds=500)))
        self.assertTrue(transcriber.process_pending(spk_q))

        # Chunk 4 (after phrase_timeout): silence reset -> NO overlap retention, NO stitching.
        chunk4 = b"\xcc\xcc\xcc\xcc"
        spk_q.put((chunk4, t0 + timedelta(seconds=5)))
        self.assertTrue(transcriber.process_pending(spk_q))
        self.assertEqual(model.transcribe_pcm.call_args_list[3].args[0], chunk4)

        chronological = transcriber.get_chronological_transcript()
        self.assertEqual(
            chronological,
            (
                f"{REMOTE_SPEAKER_LABEL}: [один два три чотири]\n\n"
                f"{REMOTE_SPEAKER_LABEL}: [п'ять шість сім]\n\n"
                f"{REMOTE_SPEAKER_LABEL}: [три чотири після паузи]\n\n"
            ),
        )

    def test_topic_transcript_includes_is_new_phrase_flag(self) -> None:
        class _MonoSource:
            SAMPLE_RATE = 10
            SAMPLE_WIDTH = 2
            channels = 1

        bus = EventBus()
        events = []
        bus.subscribe(TOPIC_TRANSCRIPT, events.append)

        model = MagicMock()
        model.transcribe_pcm.side_effect = ["Перше", "Перше слово", "Друге"]
        cfg = AppConfig(phrase_timeout=2.0, max_phrase_seconds=10, max_phrases=10)
        transcriber = AudioTranscriber(
            mic_source=None,
            speaker_source=_MonoSource(),
            model=model,
            config=cfg,
            log_manager=LogManager(emit_to_stdlib=False),
            event_bus=bus,
        )

        t0 = datetime(2026, 11, 21, 12, 0, 0, tzinfo=timezone.utc)
        spk_q: queue.Queue = queue.Queue()

        # First chunk: new_phrase=True
        spk_q.put((b"\x01\x00" * 5, t0))
        self.assertTrue(transcriber.process_pending(spk_q))
        self.assertTrue(events[-1].payload["entries"][0]["is_new_phrase"])

        # Second chunk within phrase_timeout and under max_bytes: new_phrase=False
        spk_q.put((b"\x02\x00" * 5, t0 + timedelta(seconds=1)))
        self.assertTrue(transcriber.process_pending(spk_q))
        self.assertFalse(events[-1].payload["entries"][0]["is_new_phrase"])

        # Third chunk after phrase_timeout: new_phrase=True
        spk_q.put((b"\x03\x00" * 5, t0 + timedelta(seconds=5)))
        self.assertTrue(transcriber.process_pending(spk_q))
        self.assertTrue(events[-1].payload["entries"][0]["is_new_phrase"])


if __name__ == "__main__":
    unittest.main()
