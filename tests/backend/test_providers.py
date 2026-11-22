"""Unit tests for backend.providers using mocked audio/API clients."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import tempfile
import threading
import unittest
from unittest.mock import MagicMock
import wave

import httpx

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_RESPONSE
from backend.core.logging import LogManager
from backend.providers import (
    GeminiResponder,
    GeminiTranscriber,
    OpenAIWhisperTranscriber,
    RemoteWhisperTranscriber,
    ResponderProvider,
    TranscriberProvider,
    WhisperLocalTranscriber,
    create_transcriber,
)


from backend.providers.remote_whisper import resolve_remote_whisper_server_script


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

    def test_anti_hallucination_params_and_segment_filtering(self) -> None:
        fake_model = MagicMock()
        fake_model.transcribe.return_value = (
            [
                SimpleNamespace(text="  Валідний текст  ", no_speech_prob=0.1, avg_logprob=-0.2),
                SimpleNamespace(text="Тиша галюцинація", no_speech_prob=0.75, avg_logprob=-0.2),
                SimpleNamespace(text="Низька ймовірність", no_speech_prob=0.1, avg_logprob=-1.5),
                SimpleNamespace(text="   ", no_speech_prob=0.0, avg_logprob=0.0),
                SimpleNamespace(text="Ще один сегмент", no_speech_prob=0.55, avg_logprob=-1.0),
            ],
            None,
        )

        provider = WhisperLocalTranscriber(
            model=fake_model,
            log_manager=LogManager(emit_to_stdlib=False),
        )
        result = provider.transcribe_pcm(b"\x01\x00" * 320, sample_rate=16000, sample_width=2, channels=1)
        self.assertEqual(result, "Валідний текст Ще один сегмент")

        _, kwargs = fake_model.transcribe.call_args
        self.assertEqual(kwargs["no_speech_threshold"], 0.5)
        self.assertEqual(kwargs["log_prob_threshold"], -1.0)
        self.assertEqual(kwargs["compression_ratio_threshold"], 2.2)
        self.assertEqual(kwargs["vad_parameters"], {"min_silence_duration_ms": 500, "threshold": 0.5})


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

    def test_send_chat_message_stream_history_and_transcript_context(self) -> None:
        client = MagicMock()
        captured = {}

        def stream_side_effect(model, contents, config):
            captured["model"] = model
            captured["contents"] = contents
            captured["config"] = config
            return iter([SimpleNamespace(text="Формула: "), SimpleNamespace(text="$E = mc^2$")])

        client.models.generate_content_stream.side_effect = stream_side_effect

        responder = GeminiResponder(
            models=("m1",),
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(emit_to_stdlib=False),
        )

        history = [
            {"role": "user", "text": "Привіт"},
            SimpleNamespace(role="assistant", text="Вітаю! Чим допомогти?"),
        ]
        chunks = list(
            responder.send_chat_message_stream(
                "Поясни формулу",
                history=history,
                transcript_context="Співрозмовник: [Поясни E=mc^2]",
                system_prompt="Custom chat sys",
            )
        )

        self.assertEqual(len(chunks), 3)
        self.assertFalse(chunks[0].is_final)
        self.assertTrue(chunks[-1].is_final)
        self.assertFalse(chunks[-1].cancelled)
        self.assertEqual(chunks[-1].text, "Формула: $E = mc^2$")

        contents = captured["contents"]
        self.assertEqual(len(contents), 3)
        self.assertEqual(contents[0], {"role": "user", "parts": [{"text": "Привіт"}]})
        self.assertEqual(contents[1], {"role": "model", "parts": [{"text": "Вітаю! Чим допомогти?"}]})
        self.assertIn("Співрозмовник: [Поясни E=mc^2]", contents[2]["parts"][0]["text"])
        self.assertIn("Поясни формулу", contents[2]["parts"][0]["text"])
        self.assertEqual(captured["config"].system_instruction, "Custom chat sys")

    def test_send_chat_message_stream_cancellation_and_validation(self) -> None:
        client = MagicMock()
        cancel_event = threading.Event()

        def stream_chunks(model, contents, config):
            yield SimpleNamespace(text="Частина 1 ")
            cancel_event.set()
            yield SimpleNamespace(text="Частина 2 (не має потрапити)")

        client.models.generate_content_stream.side_effect = stream_chunks

        responder = GeminiResponder(
            models=("m1", "m2"),
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(emit_to_stdlib=False),
        )

        chunks = list(responder.send_chat_message_stream("Питання", cancel_event=cancel_event))
        self.assertEqual(len(chunks), 2)
        self.assertFalse(chunks[0].is_final)
        self.assertTrue(chunks[1].is_final)
        self.assertTrue(chunks[1].cancelled)
        self.assertEqual(chunks[1].text, "Частина 1")
        # Cancellation must not fall back to m2.
        self.assertEqual(client.models.generate_content_stream.call_count, 1)

        # Pre-cancelled event returns immediately without calling the API.
        pre_cancelled = threading.Event()
        pre_cancelled.set()
        pre_chunks = list(responder.send_chat_message_stream("Питання", cancel_event=pre_cancelled))
        self.assertEqual(len(pre_chunks), 1)
        self.assertTrue(pre_chunks[0].is_final)
        self.assertTrue(pre_chunks[0].cancelled)
        self.assertEqual(pre_chunks[0].text, "")
        self.assertEqual(client.models.generate_content_stream.call_count, 1)

        with self.assertRaises(ValueError):
            list(responder.send_chat_message_stream("   "))

    def test_gemini_responder_active_model_priority_and_set_active_model(self) -> None:
        client = MagicMock()
        called_models: list[str] = []

        def stream_side_effect(model, contents, config):
            called_models.append(model)
            if model == "custom-model":
                raise RuntimeError("503 UNAVAILABLE")
            return iter([SimpleNamespace(text=f"Відповідь від {model}")])

        client.models.generate_content_stream.side_effect = stream_side_effect

        responder = GeminiResponder(
            models=("m1", "m2", "m3"),
            active_model="m3",
            client=client,
            types_module=_fake_types_module(),
            log_manager=LogManager(emit_to_stdlib=False),
        )
        self.assertEqual(responder.active_model, "m3")
        self.assertEqual(responder.models, ("m3", "m1", "m2"))

        text, used_model, _ttft = responder.generate_response("Питання 1")
        self.assertEqual(used_model, "m3")
        self.assertEqual(text, "Відповідь від m3")
        self.assertEqual(called_models, ["m3"])

        # Runtime switch to a custom model that fails transiently -> falls back to m1
        called_models.clear()
        selected = responder.set_active_model("custom-model")
        self.assertEqual(selected, "custom-model")
        self.assertEqual(responder.models, ("custom-model", "m1", "m2", "m3"))

        text2, used_model2, _ttft2 = responder.generate_response("Питання 2")
        self.assertEqual(called_models, ["custom-model", "m1"])
        self.assertEqual(used_model2, "m1")
        self.assertEqual(text2, "Відповідь від m1")

        # Runtime switch to m2 and reset to default
        self.assertEqual(responder.set_active_model("m2"), "m2")
        self.assertEqual(responder.models, ("m2", "m1", "m3"))
        self.assertEqual(responder.set_active_model(None), "m1")
        self.assertEqual(responder.models, ("m1", "m2", "m3"))


class TestRemoteWhisperTranscriber(unittest.TestCase):
    def test_transcribe_success_auth_and_error(self) -> None:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = {"text": "  Привіт з RTX 3090  "}
        mock_client.post.return_value = mock_response

        provider = RemoteWhisperTranscriber(
            base_url="http://127.0.0.1:8765/",
            model="large-v3-turbo",
            api_key="secret-token",
            language="uk",
            initial_prompt="prompt",
            log_manager=LogManager(emit_to_stdlib=False),
            client=mock_client,
        )
        self.assertIsInstance(provider, TranscriberProvider)
        self.assertEqual(provider.base_url, "http://127.0.0.1:8765")

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "sample.wav"
            _write_test_wav(wav_path)
            text = provider.get_transcription(str(wav_path))
            self.assertEqual(text, "Привіт з RTX 3090")

            call_kwargs = mock_client.post.call_args.kwargs
            self.assertEqual(call_kwargs["headers"], {"Authorization": "Bearer secret-token"})
            self.assertEqual(call_kwargs["data"]["language"], "uk")
            self.assertEqual(call_kwargs["data"]["initial_prompt"], "prompt")
            self.assertIn("file", call_kwargs["files"])

            self.assertEqual(provider.get_transcription(str(Path(tmp) / "missing.wav")), "")

            mock_client.post.side_effect = RuntimeError("timeout")
            self.assertEqual(provider.get_transcription(str(wav_path)), "")

    def test_ssh_tunnel_lifecycle_and_errors(self) -> None:
        mock_client = MagicMock()
        fake_proc = MagicMock()
        fake_proc.poll.return_value = None
        popen_factory = MagicMock(return_value=fake_proc)

        provider = RemoteWhisperTranscriber(
            ssh_enabled=True,
            ssh_host="user@rtx3090",
            ssh_port=2222,
            ssh_local_port=8765,
            ssh_remote_port=8765,
            log_manager=LogManager(emit_to_stdlib=False),
            client=mock_client,
            popen_factory=popen_factory,
        )

        cmd = popen_factory.call_args.args[0]
        self.assertEqual(
            cmd,
            [
                "ssh",
                "-N",
                "-L",
                "8765:127.0.0.1:8765",
                "user@rtx3090",
                "-p",
                "2222",
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ServerAliveInterval=15",
            ],
        )

        provider.close()
        fake_proc.terminate.assert_called_once()
        fake_proc.wait.assert_called_once()
        # Idempotent close
        provider.close()
        fake_proc.terminate.assert_called_once()

        with self.assertRaises(ValueError):
            RemoteWhisperTranscriber(
                ssh_enabled=True,
                ssh_host="",
                client=mock_client,
                popen_factory=popen_factory,
            )

        failed_proc = MagicMock()
        failed_proc.poll.return_value = 255
        failed_proc.returncode = 255
        failed_proc.stderr.read.return_value = b"Permission denied"
        with self.assertRaises(RuntimeError):
            RemoteWhisperTranscriber(
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                client=mock_client,
                popen_factory=MagicMock(return_value=failed_proc),
            )

    def test_create_transcriber_remote_mode(self) -> None:
        cfg = AppConfig(
            transcription_mode="remote",
            remote_whisper_url="http://127.0.0.1:9001",
            remote_whisper_model="large-v3",
        )
        with unittest.mock.patch("backend.providers.remote_whisper.httpx.Client") as mock_http_cls:
            provider = create_transcriber(
                mode="remote",
                config=cfg,
                log_manager=LogManager(emit_to_stdlib=False),
            )
            self.assertIsInstance(provider, RemoteWhisperTranscriber)
            self.assertEqual(provider.beam_size, 1)
            mock_http_cls.assert_called_once()
            provider.close()

    def test_ssh_start_command_argv_and_health_polling(self) -> None:
        mock_client = MagicMock()
        health_ok_resp = MagicMock()
        health_ok_resp.json.return_value = {
            "status": "ok",
            "model": "large-v3-turbo",
            "device": "cuda",
        }
        mock_client.get.side_effect = [
            RuntimeError("connection refused"),
            RuntimeError("connection refused"),
            health_ok_resp,
        ]

        fake_proc = MagicMock()
        fake_proc.poll.return_value = None
        close_order: list[str] = []
        fake_proc.stdin.close.side_effect = lambda: close_order.append("stdin.close")
        fake_proc.terminate.side_effect = lambda: close_order.append("terminate")
        popen_factory = MagicMock(return_value=fake_proc)

        start_cmd = "cd ~/Prompter && python scripts/remote_whisper_server.py --port 8766"
        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            provider = RemoteWhisperTranscriber(
                base_url="http://127.0.0.1:8766",
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_port=2222,
                ssh_local_port=8766,
                ssh_remote_port=8766,
                ssh_start_command=start_cmd,
                ssh_ready_timeout=5.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=popen_factory,
            )

        cmd = popen_factory.call_args.args[0]
        self.assertNotIn("-N", cmd)
        self.assertEqual(
            cmd,
            [
                "ssh",
                "-L",
                "8766:127.0.0.1:8766",
                "-p",
                "2222",
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ServerAliveInterval=15",
                "user@rtx3090",
                start_cmd,
            ],
        )
        self.assertEqual(popen_factory.call_args.kwargs["stdin"], subprocess.PIPE)
        self.assertEqual(mock_client.get.call_count, 3)
        provider.close()
        fake_proc.stdin.close.assert_called_once()
        fake_proc.terminate.assert_called_once()
        self.assertEqual(close_order, ["stdin.close", "terminate"])

    def test_ssh_start_command_fails_fast_and_cleans_up(self) -> None:
        mock_client = MagicMock()
        mock_client.get.side_effect = RuntimeError("connection refused")

        exited_proc = MagicMock()
        # First poll in _start_ssh_tunnel -> None; second poll in _wait_for_remote_ready -> 127
        exited_proc.poll.side_effect = [None, 127, 127]
        exited_proc.stderr.read.return_value = b"python: command not found"

        with self.assertRaises(RuntimeError) as ctx:
            RemoteWhisperTranscriber(
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_start_command="python missing.py",
                ssh_ready_timeout=5.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=MagicMock(return_value=exited_proc),
            )
        self.assertIn("127", str(ctx.exception))
        self.assertIn("command not found", str(ctx.exception))
        mock_client.get.assert_not_called()

        # Timeout case terminates ssh process cleanly
        hanging_proc = MagicMock()
        hanging_proc.poll.return_value = None
        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            with self.assertRaises(RuntimeError):
                RemoteWhisperTranscriber(
                    ssh_enabled=True,
                    ssh_host="user@rtx3090",
                    ssh_start_command="sleep 60",
                    ssh_ready_timeout=0.5,
                    ssh_poll_interval=0.2,
                    log_manager=LogManager(emit_to_stdlib=False),
                    client=mock_client,
                    popen_factory=MagicMock(return_value=hanging_proc),
                )
        hanging_proc.terminate.assert_called_once()

    def test_create_transcriber_passes_ssh_start_command(self) -> None:
        cfg = AppConfig(
            transcription_mode="remote",
            remote_ssh_enabled=True,
            remote_ssh_host="user@rtx3090",
            remote_ssh_start_command="python remote.py",
            remote_ssh_dir="E:\\prompter-remote",
        )
        with unittest.mock.patch("backend.providers.RemoteWhisperTranscriber") as mock_cls:
            create_transcriber(
                mode="remote",
                config=cfg,
                log_manager=LogManager(emit_to_stdlib=False),
            )
            mock_cls.assert_called_once()
            self.assertEqual(
                mock_cls.call_args.kwargs["ssh_start_command"],
                "python remote.py",
            )
            self.assertEqual(
                mock_cls.call_args.kwargs["ssh_dir"],
                "E:\\prompter-remote",
            )

    def test_ssh_tunnel_without_start_command_waits_for_health_readiness(self) -> None:
        mock_client = MagicMock()
        health_ok_resp = MagicMock()
        health_ok_resp.json.return_value = {
            "status": "ok",
            "model": "large-v3-turbo",
            "device": "cuda",
        }
        mock_client.get.side_effect = [
            RuntimeError("connection refused"),
            RuntimeError("connection refused"),
            health_ok_resp,
        ]

        fake_proc = MagicMock()
        fake_proc.poll.return_value = None
        close_order: list[str] = []
        fake_proc.stdin.close.side_effect = lambda: close_order.append("stdin.close")
        fake_proc.terminate.side_effect = lambda: close_order.append("terminate")
        popen_factory = MagicMock(return_value=fake_proc)

        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            provider = RemoteWhisperTranscriber(
                base_url="http://127.0.0.1:8765",
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_port=2222,
                ssh_local_port=8765,
                ssh_remote_port=8765,
                ssh_start_command="",
                ssh_ready_timeout=5.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=popen_factory,
            )

        cmd = popen_factory.call_args.args[0]
        self.assertIn("-N", cmd)
        self.assertEqual(popen_factory.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(mock_client.get.call_count, 3)
        provider.close()
        fake_proc.stdin.close.assert_called_once()
        fake_proc.terminate.assert_called_once()
        self.assertEqual(close_order, ["stdin.close", "terminate"])

    def test_ssh_tunnel_without_start_command_early_exit_and_timeout(self) -> None:
        mock_client = MagicMock()
        mock_client.get.side_effect = RuntimeError("connection refused")

        exited_proc = MagicMock()
        exited_proc.poll.side_effect = [None, 255, 255]
        exited_proc.stderr.read.return_value = b"bind: Address already in use"

        with self.assertRaises(RuntimeError) as ctx:
            RemoteWhisperTranscriber(
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_start_command="",
                ssh_ready_timeout=5.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=MagicMock(return_value=exited_proc),
            )
        self.assertIn("255", str(ctx.exception))
        self.assertIn("Address already in use", str(ctx.exception))
        mock_client.get.assert_not_called()

        hanging_proc = MagicMock()
        hanging_proc.poll.return_value = None
        with (
            unittest.mock.patch("backend.providers.remote_whisper.time.sleep"),
            unittest.mock.patch(
                "backend.providers.remote_whisper.resolve_remote_whisper_server_script",
                return_value=None,
            ),
        ):
            with self.assertRaises(RuntimeError):
                RemoteWhisperTranscriber(
                    ssh_enabled=True,
                    ssh_host="user@rtx3090",
                    ssh_start_command="",
                    ssh_ready_timeout=0.5,
                    ssh_poll_interval=0.2,
                    log_manager=LogManager(emit_to_stdlib=False),
                    client=mock_client,
                    popen_factory=MagicMock(return_value=hanging_proc),
                )
        hanging_proc.terminate.assert_called_once()

    def test_resolve_remote_whisper_server_script_frozen_and_repo(self) -> None:
        resolved = resolve_remote_whisper_server_script()
        self.assertIsNotNone(resolved)
        self.assertTrue(resolved.is_file())
        self.assertEqual(resolved.name, "remote_whisper_server.py")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            meipass_dir = tmp_path / "meipass"
            (meipass_dir / "scripts").mkdir(parents=True)
            meipass_script = meipass_dir / "scripts" / "remote_whisper_server.py"
            meipass_script.write_text("# meipass", encoding="utf-8")

            exe_dir = tmp_path / "exe"
            (exe_dir / "scripts").mkdir(parents=True)
            exe_script = exe_dir / "scripts" / "remote_whisper_server.py"
            exe_script.write_text("# exe", encoding="utf-8")

            with (
                unittest.mock.patch.object(sys, "frozen", True, create=True),
                unittest.mock.patch.object(sys, "_MEIPASS", str(meipass_dir), create=True),
                unittest.mock.patch.object(sys, "executable", str(exe_dir / "Prompter.exe")),
            ):
                self.assertEqual(resolve_remote_whisper_server_script(), meipass_script)

            meipass_script.unlink()
            with (
                unittest.mock.patch.object(sys, "frozen", True, create=True),
                unittest.mock.patch.object(sys, "_MEIPASS", str(meipass_dir), create=True),
                unittest.mock.patch.object(sys, "executable", str(exe_dir / "Prompter.exe")),
            ):
                self.assertEqual(resolve_remote_whisper_server_script(), exe_script)

    def test_auto_bootstrap_when_health_unreachable_and_script_found(self) -> None:
        mock_client = MagicMock()
        health_ok_resp = MagicMock()
        health_ok_resp.json.return_value = {
            "status": "ok",
            "model": "large-v3-turbo",
            "device": "cuda",
        }
        # First probe attempts on plain tunnel fail, then bootstrap tunnel /health succeeds
        probe_calls = 0

        def fake_get(*_args, **_kwargs):
            nonlocal probe_calls
            probe_calls += 1
            if popen_factory.call_count < 2:
                raise RuntimeError("connection refused")
            return health_ok_resp

        mock_client.get.side_effect = fake_get

        plain_proc = MagicMock()
        plain_proc.poll.return_value = None
        bootstrap_proc = MagicMock()
        bootstrap_proc.poll.return_value = None
        boot_close_order: list[str] = []
        bootstrap_proc.stdin.close.side_effect = lambda: boot_close_order.append("stdin.close")
        bootstrap_proc.terminate.side_effect = lambda: boot_close_order.append("terminate")
        popen_factory = MagicMock(side_effect=[plain_proc, bootstrap_proc])

        run_results = [
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ]
        run_factory = MagicMock(side_effect=run_results)

        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            provider = RemoteWhisperTranscriber(
                base_url="http://127.0.0.1:8766",
                model="large-v3-turbo",
                api_key="sec-tok",
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_port=2222,
                ssh_local_port=8766,
                ssh_remote_port=9000,
                ssh_start_command="",
                ssh_ready_timeout=5.0,
                ssh_probe_timeout=0.25,
                ssh_bootstrap_timeout=60.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=popen_factory,
                run_factory=run_factory,
            )

        self.assertGreaterEqual(probe_calls, 2)
        self.assertEqual(popen_factory.call_count, 2)
        plain_proc.terminate.assert_called_once()

        # Verify scp command
        self.assertEqual(run_factory.call_count, 2)
        scp_cmd = run_factory.call_args_list[1].args[0]
        self.assertEqual(scp_cmd[0], "scp")
        self.assertIn("-P", scp_cmd)
        self.assertIn("2222", scp_cmd)
        self.assertTrue(scp_cmd[3].endswith("remote_whisper_server.py"))
        self.assertEqual(scp_cmd[4], "user@rtx3090:~/.prompter-remote/remote_whisper_server.py")

        # Verify bootstrap ssh -L command (no -N, shell-agnostic python -c)
        self.assertEqual(popen_factory.call_args_list[0].kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(popen_factory.call_args_list[1].kwargs["stdin"], subprocess.PIPE)
        boot_cmd = popen_factory.call_args_list[1].args[0]
        self.assertNotIn("-N", boot_cmd)
        self.assertEqual(boot_cmd[0:3], ["ssh", "-L", "8766:127.0.0.1:9000"])
        remote_py = boot_cmd[-1]
        self.assertTrue(remote_py.startswith('python -c "'))
        self.assertIn(".prompter-remote", remote_py)
        self.assertIn(".venv", remote_py)
        self.assertIn("faster-whisper", remote_py)
        self.assertIn("nvidia/cublas/bin", remote_py)
        self.assertIn("nvidia/cudnn/bin", remote_py)
        self.assertIn("nvidia-cublas-cu12", remote_py)
        self.assertIn("nvidia-cudnn-cu12", remote_py)
        self.assertIn("'--port', '9000'", remote_py)
        self.assertIn("'--model', 'large-v3-turbo'", remote_py)
        self.assertIn("'--exit-on-disconnect'", remote_py)
        self.assertIn("'--api-key', 'sec-tok'", remote_py)

        provider.close()
        bootstrap_proc.stdin.close.assert_called_once()
        bootstrap_proc.terminate.assert_called_once()
        self.assertEqual(boot_close_order, ["stdin.close", "terminate"])

        # Verify scp failure surfaces RuntimeError
        mock_client_fail = MagicMock()
        mock_client_fail.get.side_effect = RuntimeError("connection refused")
        plain_proc_fail = MagicMock()
        plain_proc_fail.poll.return_value = None
        run_fail = MagicMock(
            side_effect=[
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=1, stdout="", stderr="scp: permission denied"),
            ]
        )
        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            with self.assertRaises(RuntimeError) as ctx:
                RemoteWhisperTranscriber(
                    ssh_enabled=True,
                    ssh_host="user@rtx3090",
                    ssh_probe_timeout=0.2,
                    ssh_poll_interval=0.05,
                    log_manager=LogManager(emit_to_stdlib=False),
                    client=mock_client_fail,
                    popen_factory=MagicMock(return_value=plain_proc_fail),
                    run_factory=run_fail,
                )
        self.assertIn("scp", str(ctx.exception))

    def test_get_transcription_logs_http_status_error_detail(self) -> None:
        mock_client = MagicMock()
        log_mgr = LogManager(emit_to_stdlib=False)
        provider = RemoteWhisperTranscriber(
            base_url="http://127.0.0.1:8765",
            log_manager=log_mgr,
            client=mock_client,
        )

        req = httpx.Request("POST", "http://127.0.0.1:8765/transcribe")
        long_detail = "Library cublas64_12.dll is not found or cannot be loaded: " + ("x" * 400)
        resp = httpx.Response(500, request=req, text=long_detail)
        err_resp = MagicMock()
        err_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server error '500 Internal Server Error'",
            request=req,
            response=resp,
        )
        mock_client.post.return_value = err_resp

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "sample.wav"
            _write_test_wav(wav_path)
            log_mgr.clear_logs()
            self.assertEqual(provider.get_transcription(str(wav_path)), "")

            entries, _ = log_mgr.get_entries_since(0)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].level, "ERROR")
            self.assertIn("500", entries[0].message)
            self.assertIn("Library cublas64_12.dll is not found", entries[0].message)
            self.assertNotIn("x" * 310, entries[0].message)

            # Empty response body should still log cleanly without trailing detail=
            log_mgr.clear_logs()
            empty_resp = httpx.Response(500, request=req, text="")
            err_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server error '500 Internal Server Error'",
                request=req,
                response=empty_resp,
            )
            self.assertEqual(provider.get_transcription(str(wav_path)), "")
            entries_empty, _ = log_mgr.get_entries_since(0)
            self.assertEqual(len(entries_empty), 1)
            self.assertNotIn("detail=", entries_empty[0].message)

    def test_auto_bootstrap_custom_ssh_dir_windows_path(self) -> None:
        mock_client = MagicMock()
        health_ok_resp = MagicMock()
        health_ok_resp.json.return_value = {
            "status": "ok",
            "model": "large-v3-turbo",
            "device": "cuda",
        }

        def fake_get(*_args, **_kwargs):
            if popen_factory.call_count < 2:
                raise RuntimeError("connection refused")
            return health_ok_resp

        mock_client.get.side_effect = fake_get

        plain_proc = MagicMock()
        plain_proc.poll.return_value = None
        bootstrap_proc = MagicMock()
        bootstrap_proc.poll.return_value = None
        popen_factory = MagicMock(side_effect=[plain_proc, bootstrap_proc])
        run_factory = MagicMock(
            side_effect=[
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
            ]
        )

        with unittest.mock.patch("backend.providers.remote_whisper.time.sleep"):
            provider = RemoteWhisperTranscriber(
                base_url="http://127.0.0.1:8766",
                model="large-v3-turbo",
                ssh_enabled=True,
                ssh_host="user@rtx3090",
                ssh_port=22,
                ssh_local_port=8766,
                ssh_remote_port=8766,
                ssh_dir="E:\\prompter-remote",
                ssh_ready_timeout=5.0,
                ssh_probe_timeout=0.25,
                ssh_bootstrap_timeout=60.0,
                ssh_poll_interval=0.05,
                log_manager=LogManager(emit_to_stdlib=False),
                client=mock_client,
                popen_factory=popen_factory,
                run_factory=run_factory,
            )

        mkdir_cmd = run_factory.call_args_list[0].args[0]
        self.assertIn("pathlib.Path('E:/prompter-remote').expanduser()", mkdir_cmd[-1])

        scp_cmd = run_factory.call_args_list[1].args[0]
        self.assertEqual(scp_cmd[-1], "user@rtx3090:E:/prompter-remote/remote_whisper_server.py")

        boot_cmd = popen_factory.call_args_list[1].args[0]
        remote_py = boot_cmd[-1]
        self.assertIn("pathlib.Path('E:/prompter-remote').expanduser()", remote_py)
        self.assertIn("'--project-dir', str(base)", remote_py)
        self.assertNotIn("Path.home() / '.prompter-remote'", remote_py)

        provider.close()


if __name__ == "__main__":
    unittest.main()
