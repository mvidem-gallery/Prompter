"""Unit tests for backend.providers using mocked audio/API clients."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
import unittest
from unittest.mock import MagicMock
import wave

from backend.core.events import EventBus, TOPIC_RESPONSE
from backend.core.logging import LogManager
from backend.providers import (
    GeminiResponder,
    GeminiTranscriber,
    OpenAIWhisperTranscriber,
    ResponderProvider,
    TranscriberProvider,
    WhisperLocalTranscriber,
    create_transcriber,
)


def _write_test_wav(path: Path, frames: bytes = b"\x00\x01" * 160, rate: int = 16000) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(frames)


def _fake_types_module() -> SimpleNamespace:
    return SimpleNamespace(
        ThinkingLevel=SimpleNamespace(MINIMAL="MINIMAL", LOW="LOW"),
        ThinkingConfig=lambda **kw: SimpleNamespace(**kw),
        GenerateContentConfig=lambda **kw: SimpleNamespace(**kw),
        Part=SimpleNamespace(from_bytes=lambda **kw: SimpleNamespace(**kw)),
    )


class TestWhisperLocalTranscriber(unittest.TestCase):
    def test_protocol_and_transcribe_pcm_and_wav(self) -> None:
        fake_model = MagicMock()
        fake_model.transcribe.return_value = ([SimpleNamespace(text="Привіт"), SimpleNamespace(text="світ")], None)

        logs = LogManager(emit_to_stdlib=False)
        provider = WhisperLocalTranscriber(model=fake_model, log_manager=logs)
        self.assertIsInstance(provider, TranscriberProvider)

        pcm_text = provider.transcribe_pcm(b"\x01\x00" * 320, sample_rate=16000, sample_width=2, channels=1)
        self.assertEqual(pcm_text, "Привіт світ")

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "sample.wav"
            _write_test_wav(wav_path)
            wav_text = provider.get_transcription(str(wav_path))
            self.assertEqual(wav_text, "Привіт світ")

            self.assertEqual(provider.get_transcription(str(Path(tmp) / "missing.wav")), "")


class TestOpenAIWhisperTranscriber(unittest.TestCase):
    def test_transcribe_success_and_error(self) -> None:
        client = MagicMock()
        client.audio.transcriptions.create.return_value = SimpleNamespace(text="  Тест OpenAI  ")

        provider = OpenAIWhisperTranscriber(client=client, log_manager=LogManager(emit_to_stdlib=False))
        self.assertIsInstance(provider, TranscriberProvider)

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "sample.wav"
            _write_test_wav(wav_path)
            self.assertEqual(provider.get_transcription(str(wav_path)), "Тест OpenAI")

            client.audio.transcriptions.create.side_effect = RuntimeError("network down")
            self.assertEqual(provider.get_transcription(str(wav_path)), "")


class TestGeminiProviders(unittest.TestCase):
    def test_gemini_transcriber(self) -> None:
        client = MagicMock()
        client.models.generate_content.return_value = SimpleNamespace(text=" Розпізнаний текст ")

        provider = GeminiTranscriber(
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(emit_to_stdlib=False),
        )
        self.assertIsInstance(provider, TranscriberProvider)

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "sample.wav"
            _write_test_wav(wav_path)
            self.assertEqual(provider.get_transcription(str(wav_path)), "Розпізнаний текст")

            empty_wav = Path(tmp) / "empty.wav"
            _write_test_wav(empty_wav, frames=b"")
            self.assertEqual(provider.get_transcription(str(empty_wav)), "")

    def test_gemini_responder_streaming_and_fallback(self) -> None:
        client = MagicMock()

        def stream_side_effect(model, contents, config):
            if model == "m1":
                raise RuntimeError("503 UNAVAILABLE")
            return iter([SimpleNamespace(text="Перша "), SimpleNamespace(text="частина.")])

        client.models.generate_content_stream.side_effect = stream_side_effect

        bus = EventBus()
        responder = GeminiResponder(
            models=("m1", "m2"),
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(event_bus=bus, emit_to_stdlib=False),
            event_bus=bus,
        )
        self.assertIsInstance(responder, ResponderProvider)

        partials = []
        text, used_model, _ttft = responder.generate_response(
            "Співрозмовник: [Що таке GIL?]",
            on_chunk=lambda partial, model, _t: partials.append((partial, model)),
        )

        self.assertEqual(text, "Перша частина.")
        self.assertEqual(used_model, "m2")
        self.assertEqual(responder.active_model, "m2")
        self.assertEqual(partials, [("Перша", "m2"), ("Перша частина.", "m2")])

    def test_gemini_responder_background_loop(self) -> None:
        client = MagicMock()
        client.models.generate_content_stream.return_value = iter([SimpleNamespace(text="Готова відповідь")])

        bus = EventBus()
        published = []
        bus.subscribe(TOPIC_RESPONSE, published.append)

        responder = GeminiResponder(
            models=("m1",),
            response_interval=0.0,
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(event_bus=bus, emit_to_stdlib=False),
            event_bus=bus,
        )

        transcriber = MagicMock()
        transcriber.transcript_changed_event = threading.Event()
        transcriber.get_chronological_transcript.return_value = "Співрозмовник: [Поясни asyncio]"

        stop_event = threading.Event()
        worker = threading.Thread(
            target=responder.respond_to_transcriber,
            args=(transcriber, stop_event),
            daemon=True,
        )
        worker.start()
        transcriber.transcript_changed_event.set()

        for _ in range(40):
            if responder.get_response() == "Готова відповідь":
                break
            threading.Event().wait(0.02)

        stop_event.set()
        worker.join(timeout=1.0)

        self.assertEqual(responder.get_response(), "Готова відповідь")
        self.assertTrue(any(e.payload.get("is_final") for e in published))

    def test_create_transcriber_invalid_mode(self) -> None:
        with self.assertRaises(ValueError):
            create_transcriber("unknown")


if __name__ == "__main__":
    unittest.main()
