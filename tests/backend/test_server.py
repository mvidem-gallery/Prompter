from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from fastapi.testclient import TestClient as _BaseTestClient

from backend.core.config import (
    AVAILABLE_GEMINI_MODELS,
    DEFAULT_STUDENT_CHAT_PROMPT,
    DEFAULT_STUDENT_INTERVIEW_PROMPT,
    AppConfig,
)
from backend.core.events import EventBus, TOPIC_RESPONSE, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.base import StreamChunk
from backend.server.app import ServerRuntime, create_app, resolve_frontend_dist_dir
from backend.server.schemas import AudioDeviceSchema, AudioDevicesResponse, ConfigUpdateRequest
from backend.session.store import SessionStore


class TestClient(_BaseTestClient):
    """TestClient that sends the per-launch auth token with every request."""

    __test__ = False

    def __init__(self, app, *args, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        headers.setdefault("X-Prompter-Token", app.state.auth_token)
        kwargs.setdefault("base_url", "http://127.0.0.1")
        super().__init__(app, *args, headers=headers, **kwargs)
        self.ws_path = f"ws://127.0.0.1/ws?token={app.state.auth_token}"


class _FakeRecorder:
    def __init__(self, source: str = "fake-source") -> None:
        self.source = source
        self.started = False
        self.stopped = False

    def record_into_queue(self, q) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


class _FakeTranscriber:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.cleared = False
        self._transcript = "Співрозмовник: Розкажіть про FastAPI."

    def transcribe_audio_queue(self, speaker_queue, mic_queue=None, stop_event=None) -> None:
        while stop_event is not None and not stop_event.is_set():
            time.sleep(0.02)

    def get_transcript(self) -> str:
        return "" if self.cleared else self._transcript

    def clear_transcript_data(self) -> None:
        self.cleared = True


class _FakeResponder:
    def __init__(self, delay_per_chunk: float = 0.0) -> None:
        self.delay_per_chunk = delay_per_chunk
        self.active_model = "gemini-3.5-flash-lite"
        self.models = ("gemini-3.5-flash-lite",)
        self.auto_respond = True
        self.response_interval = 1.0
        self.system_prompt = ""
        self.chat_system_prompt = ""
        self.calls: list[dict] = []

    def set_active_model(self, model_name: str | None) -> str:
        self.active_model = (model_name or "").strip() or "gemini-3.5-flash-lite"
        return self.active_model

    def set_auto_respond(self, enabled: bool) -> None:
        self.auto_respond = bool(enabled)

    def update_response_interval(self, interval: float) -> None:
        self.response_interval = float(interval)

    def respond_to_transcriber(self, transcriber, stop_event=None) -> None:
        while stop_event is not None and not stop_event.is_set():
            time.sleep(0.02)

    def send_chat_message_stream(
        self,
        message: str,
        history=None,
        transcript_context=None,
        cancel_event: threading.Event | None = None,
        system_prompt: str | None = None,
    ):
        self.calls.append(
            {
                "message": message,
                "history": list(history or []),
                "transcript_context": transcript_context,
                "system_prompt": system_prompt,
            }
        )
        partials = ["Привіт, ", "Привіт, це тест $E=mc^2$."]
        for idx, text in enumerate(partials):
            if cancel_event is not None and cancel_event.is_set():
                yield StreamChunk(
                    text=text,
                    model_name=self.active_model,
                    ttft_seconds=0.05,
                    is_final=True,
                    cancelled=True,
                )
                return
            if self.delay_per_chunk > 0 and idx > 0:
                time.sleep(self.delay_per_chunk)
                if cancel_event is not None and cancel_event.is_set():
                    yield StreamChunk(
                        text=partials[0],
                        model_name=self.active_model,
                        ttft_seconds=0.05,
                        is_final=True,
                        cancelled=True,
                    )
                    return
            yield StreamChunk(
                text=text,
                model_name=self.active_model,
                ttft_seconds=0.05,
                is_final=False,
            )

        yield StreamChunk(
            text=partials[-1],
            model_name=self.active_model,
            ttft_seconds=0.05,
            is_final=True,
            cancelled=False,
        )


class TestServerBridge(unittest.TestCase):
    def _make_runtime(self, tmpdir: str, responder: _FakeResponder | None = None) -> ServerRuntime:
        bus = EventBus()
        log_manager = LogManager(event_bus=bus, emit_to_stdlib=False)
        session_store = SessionStore(event_bus=bus)
        cfg_path = Path(tmpdir) / "config.json"
        cfg = AppConfig()
        fake_responder = responder or _FakeResponder()

        return ServerRuntime(
            config=cfg,
            config_path=cfg_path,
            event_bus=bus,
            log_manager=log_manager,
            session_store=session_store,
            responder=fake_responder,
            speaker_recorder_factory=lambda c, lm: _FakeRecorder("speaker"),
            mic_recorder_factory=lambda c, lm: _FakeRecorder("mic"),
            transcriber_model_factory=lambda c, lm: object(),
            transcriber_factory=lambda **kw: _FakeTranscriber(**kw),
            responder_factory=lambda c, lm, b: fake_responder,
            device_lister=lambda: AudioDevicesResponse(
                inputs=[AudioDeviceSchema(index=1, name="Mic", sample_rate=16000, channels=1, is_input=True)],
                loopbacks=[AudioDeviceSchema(index=2, name="Speakers", sample_rate=48000, channels=2, is_loopback=True)],
            ),
        )

    def test_health_and_state_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                health = client.get("/api/health")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json()["status"], "ok")
                self.assertFalse(health.json()["recording"])

                state = client.get("/api/state")
                self.assertEqual(state.status_code, 200)
                data = state.json()
                self.assertEqual(data["session_id"], runtime.session_store.session_id)
                self.assertEqual(data["available_gemini_models"], list(AVAILABLE_GEMINI_MODELS))
                self.assertEqual(len(data["audio_devices"]["inputs"]), 1)
                self.assertEqual(len(data["audio_devices"]["loopbacks"]), 1)
                self.assertIn("widget_scales", data["config"])
                self.assertIn("layout_ratios", data["config"])

    def test_update_config_persists_clamps_and_syncs_responder(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responder = _FakeResponder()
            runtime = self._make_runtime(tmpdir, responder=responder)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                self.assertFalse(runtime.config.auto_respond)

                res = client.put(
                    "/api/config",
                    json={
                        "active_responder_model": "gemini-4-hydrogen",
                        "auto_respond": True,
                        "response_interval": 2.5,
                        "widget_scales": {"chat": 2.5, "header": 0.5},
                        "layout_ratios": {"transcript_ratio": 0.9, "composer_height": 200.0},
                    },
                )
                self.assertEqual(res.status_code, 200)
                cfg = res.json()["config"]
                self.assertEqual(cfg["active_responder_model"], "gemini-4-hydrogen")
                self.assertTrue(cfg["auto_respond"])
                self.assertEqual(cfg["response_interval"], 2.5)
                self.assertEqual(cfg["widget_scales"]["chat"], 1.6)
                self.assertEqual(cfg["widget_scales"]["header"], 0.75)
                self.assertEqual(cfg["layout_ratios"]["transcript_ratio"], 0.75)
                self.assertEqual(cfg["layout_ratios"]["composer_height"], 200.0)

                self.assertEqual(responder.active_model, "gemini-4-hydrogen")
                self.assertTrue(responder.auto_respond)
                self.assertEqual(responder.response_interval, 2.5)
                self.assertTrue((Path(tmpdir) / "config.json").is_file())

                res_off = client.put("/api/config", json={"auto_respond": False})
                self.assertEqual(res_off.status_code, 200)
                self.assertFalse(res_off.json()["config"]["auto_respond"])
                self.assertFalse(responder.auto_respond)

    def test_recording_start_and_stop(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            runtime.config.mic_enabled = True
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                start_res = client.post("/api/recording/start")
                self.assertEqual(start_res.status_code, 200)
                self.assertTrue(start_res.json()["recording"])
                self.assertTrue(start_res.json()["pipeline_ready"])
                self.assertTrue(runtime.speaker_recorder.started)
                self.assertTrue(runtime.mic_recorder.started)

                # Idempotent start
                start_again = client.post("/api/recording/start")
                self.assertEqual(start_again.status_code, 200)
                self.assertTrue(start_again.json()["recording"])

                stop_res = client.post("/api/recording/stop")
                self.assertEqual(stop_res.status_code, 200)
                self.assertFalse(stop_res.json()["recording"])
                self.assertFalse(stop_res.json()["pipeline_ready"])

    def test_chat_send_regenerate_cancel_clear_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responder = _FakeResponder()
            runtime = self._make_runtime(tmpdir, responder=responder)
            runtime.session_store.add_transcript("Співрозмовник", "Що таке GIL?")
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                # Empty message rejected
                bad_res = client.post("/api/chat/send", json={"message": "   "})
                self.assertEqual(bad_res.status_code, 400)

                # Send chat message
                send_res = client.post("/api/chat/send", json={"message": "Поясни коротко"})
                self.assertEqual(send_res.status_code, 200)
                send_data = send_res.json()
                self.assertTrue(send_data["ok"])
                self.assertTrue(send_data["user_message_id"])
                self.assertTrue(send_data["assistant_message_id"])

                # Wait briefly for background stream thread to complete
                deadline = time.time() + 2.0
                while runtime.chat_streaming and time.time() < deadline:
                    time.sleep(0.01)

                snap = runtime.session_store.snapshot()
                self.assertEqual(len(snap.chat_messages), 2)
                self.assertEqual(snap.chat_messages[0].role, "user")
                self.assertEqual(snap.chat_messages[1].role, "assistant")
                self.assertIn("E=mc^2", snap.chat_messages[1].text)
                self.assertIn("GIL", responder.calls[0]["transcript_context"] or "")

                # Regenerate
                regen_res = client.post(
                    "/api/chat/regenerate",
                    json={"message_id": send_data["assistant_message_id"]},
                )
                self.assertEqual(regen_res.status_code, 200)
                deadline = time.time() + 2.0
                while runtime.chat_streaming and time.time() < deadline:
                    time.sleep(0.01)
                msgs = runtime.session_store.snapshot().chat_messages
                self.assertEqual([m.role for m in msgs], ["user", "assistant", "assistant"])
                self.assertEqual(len(responder.calls), 2)
                self.assertEqual(responder.calls[1]["message"], "Поясни коротко")
                self.assertEqual(responder.calls[1]["history"], [])

                # Export md, json, txt
                md_res = client.get("/api/session/export?format=md")
                self.assertEqual(md_res.status_code, 200)
                self.assertIn("Що таке GIL?", md_res.text)
                self.assertIn("Поясни коротко", md_res.text)

                json_res = client.get("/api/session/export?format=json")
                self.assertEqual(json_res.status_code, 200)
                self.assertEqual(json_res.json()["session_id"], runtime.session_store.session_id)

                txt_res = client.get("/api/session/export?format=txt")
                self.assertEqual(txt_res.status_code, 200)
                self.assertIn("ТРАНСКРИПТ", txt_res.text)

                bad_fmt = client.get("/api/session/export?format=xml")
                self.assertEqual(bad_fmt.status_code, 400)

                # Clear chat keeps transcripts
                clear_chat_res = client.post("/api/chat/clear")
                self.assertEqual(clear_chat_res.status_code, 200)
                self.assertEqual(len(runtime.session_store.snapshot().chat_messages), 0)
                self.assertEqual(len(runtime.session_store.snapshot().transcripts), 1)

                # Clear session resets everything
                old_id = runtime.session_store.session_id
                clear_sess_res = client.post("/api/session/clear")
                self.assertEqual(clear_sess_res.status_code, 200)
                self.assertNotEqual(clear_sess_res.json()["session_id"], old_id)
                self.assertEqual(len(runtime.session_store.snapshot().transcripts), 0)

    def test_chat_cancel_mid_stream(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responder = _FakeResponder(delay_per_chunk=0.25)
            runtime = self._make_runtime(tmpdir, responder=responder)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                send_res = client.post("/api/chat/send", json={"message": "Довга відповідь"})
                self.assertEqual(send_res.status_code, 200)

                # Conflict while streaming
                conflict = client.post("/api/chat/send", json={"message": "Ще один"})
                self.assertEqual(conflict.status_code, 409)

                cancel_res = client.post("/api/chat/cancel")
                self.assertEqual(cancel_res.status_code, 200)
                self.assertTrue(cancel_res.json()["ok"])

                deadline = time.time() + 2.0
                while runtime.chat_streaming and time.time() < deadline:
                    time.sleep(0.01)

    def test_cancel_then_new_send_keeps_new_stream_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            responder = _FakeResponder(delay_per_chunk=0.3)
            runtime = self._make_runtime(tmpdir, responder=responder)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                first = client.post("/api/chat/send", json={"message": "перший"}).json()
                client.post("/api/chat/cancel")
                self.assertTrue(runtime.chat_streaming)  # the old thread has not exited yet
                time.sleep(0.1)
                responder.delay_per_chunk = 1.5  # the new stream outlives the old one
                second = client.post("/api/chat/send", json={"message": "другий"})
                self.assertEqual(second.status_code, 200)
                second_id = second.json()["assistant_message_id"]
                self.assertNotEqual(first["assistant_message_id"], second_id)
                time.sleep(0.6)  # the cancelled first stream exits meanwhile
                self.assertTrue(runtime.chat_streaming)
                self.assertEqual(runtime.active_chat_message_id, second_id)
                deadline = time.time() + 4.0
                while runtime.chat_streaming and time.time() < deadline:
                    time.sleep(0.01)
                self.assertFalse(runtime.chat_streaming)
                self.assertIsNone(runtime.active_chat_message_id)

    def test_websocket_streams_eventbus_topics(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                with client.websocket_connect(client.ws_path) as ws:
                    ws.send_text("ping")
                    pong = ws.receive_json()
                    self.assertEqual(pong, {"type": "pong"})

                    runtime.log_manager.log_info("Тест", "Подія логу")
                    frame_log = ws.receive_json()
                    self.assertEqual(frame_log["topic"], "log")
                    self.assertEqual(frame_log["payload"]["message"], "Подія логу")

                    runtime.event_bus.publish(
                        TOPIC_TRANSCRIPT,
                        {
                            "transcript": "Співрозмовник: Тест",
                            "entries": [{"speaker": "Співрозмовник", "text": "Тест"}],
                        },
                    )
                    tr_frames = [ws.receive_json(), ws.receive_json()]
                    frame_tr = next(f for f in tr_frames if f["topic"] == "transcript")
                    self.assertEqual(frame_tr["payload"]["entries"][0]["text"], "Тест")
                    self.assertTrue(
                        any(f["topic"] == "session" and f["payload"].get("type") == "transcript_added" for f in tr_frames)
                    )

                    runtime.event_bus.publish(
                        TOPIC_RESPONSE,
                        {"text": "Відповідь", "model_name": "gemini-4-hydrogen", "is_final": True},
                    )
                    resp_frames = [ws.receive_json(), ws.receive_json()]
                    frame_resp = next(f for f in resp_frames if f["topic"] == "response")
                    self.assertTrue(frame_resp["payload"]["is_final"])
                    self.assertTrue(
                        any(f["topic"] == "session" and f["payload"].get("type") == "response_added" for f in resp_frames)
                    )

                    # Verify transcript and response were also recorded in SessionStore
                    snap = runtime.session_store.snapshot()
                    self.assertEqual(len(snap.transcripts), 1)
                    self.assertEqual(len(snap.responses), 1)

    def test_static_frontend_dist_served_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            dist_dir = Path(tmpdir) / "dist"
            dist_dir.mkdir(parents=True)
            (dist_dir / "index.html").write_text("<html><body>Prompter UI</body></html>", encoding="utf-8")

            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=dist_dir)
            with TestClient(app) as client:
                root_res = client.get("/")
                self.assertEqual(root_res.status_code, 200)
                self.assertIn("Prompter UI", root_res.text)

                health_res = client.get("/api/health")
                self.assertEqual(health_res.status_code, 200)
                self.assertEqual(health_res.json()["status"], "ok")

    def test_websocket_forwards_session_cleared_and_chat_cleared(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                with client.websocket_connect(client.ws_path) as ws:
                    ws.send_text("ping")
                    self.assertEqual(ws.receive_json(), {"type": "pong"})

                    clear_chat_res = client.post("/api/chat/clear")
                    self.assertEqual(clear_chat_res.status_code, 200)
                    frames = [ws.receive_json(), ws.receive_json()]
                    session_chat_frames = [
                        f for f in frames if f["topic"] == "session" and f["payload"].get("type") == "chat_cleared"
                    ]
                    self.assertEqual(len(session_chat_frames), 1)

                    clear_sess_res = client.post("/api/session/clear")
                    self.assertEqual(clear_sess_res.status_code, 200)
                    sess_frame = ws.receive_json()
                    self.assertEqual(sess_frame["topic"], "session")
                    self.assertEqual(sess_frame["payload"]["type"], "session_cleared")
                    self.assertEqual(sess_frame["payload"]["session_id"], clear_sess_res.json()["session_id"])

    def test_start_recording_rollback_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            speaker = _FakeRecorder("speaker")
            runtime = self._make_runtime(tmpdir)
            runtime.config.mic_enabled = True
            runtime._speaker_recorder_factory = lambda c, lm: speaker
            runtime._mic_recorder_factory = lambda c, lm: (_ for _ in ()).throw(RuntimeError("mic init failed"))

            with self.assertRaises(RuntimeError):
                runtime.start_recording()

            self.assertTrue(speaker.started)
            self.assertTrue(speaker.stopped)
            self.assertIsNone(runtime.speaker_recorder)
            self.assertIsNone(runtime.mic_recorder)
            self.assertIsNone(runtime.transcriber)
            self.assertFalse(runtime.recording)
            self.assertFalse(runtime.pipeline_ready)
            self.assertEqual(runtime._worker_threads, [])
            self.assertEqual(runtime.log_manager.get_statuses()["audio"]["kind"], "error")

    def test_stop_recording_joins_worker_threads(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            runtime.start_recording()
            threads = list(runtime._worker_threads)
            self.assertEqual(len(threads), 2)
            self.assertTrue(all(t.is_alive() for t in threads))

            runtime.stop_recording()
            self.assertEqual(runtime._worker_threads, [])
            self.assertTrue(all(not t.is_alive() for t in threads))

    def test_audio_pipeline_config_warning_while_recording(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                client.post("/api/recording/start")

                # Non-pipeline change should keep status ok
                res_ok = client.put("/api/config", json={"auto_respond": False})
                self.assertEqual(res_ok.status_code, 200)
                self.assertEqual(runtime.log_manager.get_statuses()["audio"]["kind"], "ok")

                # Pipeline change while recording logs warning and sets warn status
                res_warn = client.put(
                    "/api/config",
                    json={"mic_enabled": True, "transcription_mode": "gemini"},
                )
                self.assertEqual(res_warn.status_code, 200)
                self.assertEqual(runtime.log_manager.get_statuses()["audio"]["kind"], "warn")
                entries, _ = runtime.log_manager.get_entries_since(0)
                warn_entries = [e for e in entries if e.level == "WARNING"]
                self.assertTrue(any("mic_enabled" in e.message for e in warn_entries))

    def test_remote_whisper_config_and_test_remote_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "missing-dist")
            with TestClient(app) as client:
                update_res = client.put(
                    "/api/config",
                    json={
                        "transcription_mode": "remote",
                        "remote_whisper_url": "http://127.0.0.1:8899",
                        "remote_whisper_model": "large-v3",
                        "remote_whisper_api_key": "tok-123",
                        "remote_ssh_enabled": False,
                        "remote_ssh_host": "user@gpu",
                        "remote_ssh_port": 2222,
                        "remote_ssh_local_port": 8899,
                        "remote_ssh_remote_port": 8765,
                        "remote_ssh_start_command": "cd ~/Prompter && python scripts/remote_whisper_server.py",
                        "remote_ssh_dir": "E:\\prompter-remote",
                    },
                )
                self.assertEqual(update_res.status_code, 200)
                cfg_data = update_res.json()["config"]
                self.assertEqual(cfg_data["transcription_mode"], "remote")
                self.assertEqual(cfg_data["remote_whisper_url"], "http://127.0.0.1:8899")
                self.assertEqual(cfg_data["remote_ssh_port"], 2222)
                self.assertEqual(
                    cfg_data["remote_ssh_start_command"],
                    "cd ~/Prompter && python scripts/remote_whisper_server.py",
                )
                self.assertEqual(cfg_data["remote_ssh_dir"], "E:\\prompter-remote")

                fake_http = MagicMock()
                fake_resp = MagicMock()
                fake_resp.json.return_value = {
                    "status": "ok",
                    "model": "large-v3-turbo",
                    "device": "cuda",
                    "gpu_name": "NVIDIA GeForce RTX 3090",
                    "model_dir": "/opt/prompter/models",
                }
                fake_http.get.return_value = fake_resp

                with patch("backend.providers.remote_whisper.httpx.Client", return_value=fake_http):
                    probe_ok = client.post("/api/transcriber/test-remote", json={})
                self.assertEqual(probe_ok.status_code, 200)
                body_ok = probe_ok.json()
                self.assertTrue(body_ok["ok"])
                self.assertEqual(body_ok["model"], "large-v3-turbo")
                self.assertEqual(body_ok["device"], "cuda")
                self.assertEqual(body_ok["gpu_name"], "NVIDIA GeForce RTX 3090")
                self.assertEqual(body_ok["model_dir"], "/opt/prompter/models")
                self.assertIsNotNone(body_ok["latency_ms"])

                fake_http.get.side_effect = RuntimeError("connection refused")
                with patch("backend.providers.remote_whisper.httpx.Client", return_value=fake_http):
                    probe_err = client.post(
                        "/api/transcriber/test-remote",
                        json={"remote_whisper_url": "http://127.0.0.1:9999"},
                    )
                self.assertEqual(probe_err.status_code, 200)
                body_err = probe_err.json()
                self.assertFalse(body_err["ok"])
                self.assertIn("connection refused", body_err["error"])

                fake_proc = MagicMock()
                fake_proc.poll.return_value = None
                fake_http.get.side_effect = None
                fake_http.get.return_value = fake_resp
                with (
                    patch("backend.providers.remote_whisper.subprocess.Popen", return_value=fake_proc) as mock_popen,
                    patch("backend.providers.remote_whisper.httpx.Client", return_value=fake_http),
                ):
                    probe_ssh = client.post(
                        "/api/transcriber/test-remote",
                        json={
                            "remote_ssh_enabled": True,
                            "remote_ssh_host": "user@gpu",
                            "remote_ssh_start_command": "python start_remote.py",
                            "remote_ssh_dir": "D:\\remote-dir",
                        },
                    )
                self.assertEqual(probe_ssh.status_code, 200)
                self.assertTrue(probe_ssh.json()["ok"])
                ssh_cmd = mock_popen.call_args.args[0]
                self.assertNotIn("-N", ssh_cmd)
                self.assertIn("python start_remote.py", ssh_cmd)
                fake_proc.terminate.assert_called_once()

    def test_previous_transcriber_model_closed_on_stop(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            close_mock = MagicMock()
            fake_model = MagicMock()
            fake_model.close = close_mock

            class _FakeTranscriberWithModel(_FakeTranscriber):
                def __init__(self, **kwargs) -> None:
                    super().__init__(**kwargs)
                    self.audio_model = kwargs.get("model")

            runtime = self._make_runtime(tmpdir)
            runtime._transcriber_model_factory = lambda c, lm: fake_model
            runtime._transcriber_factory = lambda **kw: _FakeTranscriberWithModel(**kw)
            runtime.start_recording()
            close_mock.assert_not_called()
            runtime.stop_recording()
            close_mock.assert_called_once()

    def test_in_place_transcript_update_and_clear_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime = self._make_runtime(tmpdir)
            runtime.start_recording()
            app = create_app(runtime=runtime, frontend_dist_dir=Path(tmpdir) / "no-dist")
            with TestClient(app) as client:
                with client.websocket_connect(client.ws_path) as ws:
                    runtime.session_store.add_chat_message("user", "Повідомлення в чаті")

                    # Initial phrase -> appended
                    runtime.event_bus.publish(
                        TOPIC_TRANSCRIPT,
                        {
                            "transcript": "Співрозмовник: [Привіт]\n\n",
                            "chronological": "Співрозмовник: [Привіт]\n\n",
                            "entries": [
                                {"speaker": "Співрозмовник", "text": "Привіт", "is_new_phrase": True}
                            ],
                        },
                    )
                    # Continuing phrase (is_new_phrase=False) -> replaces last entry in-place
                    runtime.event_bus.publish(
                        TOPIC_TRANSCRIPT,
                        {
                            "transcript": "Співрозмовник: [Привіт світ]\n\n",
                            "chronological": "Співрозмовник: [Привіт світ]\n\n",
                            "entries": [
                                {"speaker": "Співрозмовник", "text": "Привіт світ", "is_new_phrase": False}
                            ],
                        },
                    )

                    snap = runtime.session_store.snapshot()
                    self.assertEqual(len(snap.transcripts), 1)
                    self.assertEqual(snap.transcripts[0].text, "Привіт світ")

                    clear_res = client.post("/api/transcript/clear")
                    self.assertEqual(clear_res.status_code, 200)
                    self.assertTrue(clear_res.json()["ok"])

                    after_snap = runtime.session_store.snapshot()
                    self.assertEqual(len(after_snap.transcripts), 0)
                    self.assertEqual(len(after_snap.chat_messages), 1)
                    self.assertTrue(runtime.transcriber.cleared)

                    found_cleared = False
                    for _ in range(10):
                        frame = ws.receive_json()
                        if frame["topic"] == "session" and frame["payload"].get("type") == "transcript_cleared":
                            found_cleared = True
                            break
                    self.assertTrue(found_cleared)
            runtime.stop_recording()

    def test_resolve_frontend_dist_dir_frozen_and_source(self) -> None:
        import backend.server.app as server_app

        with patch.object(sys, "frozen", False, create=True):
            expected_source = Path(server_app.__file__).resolve().parents[2] / "frontend" / "dist"
            self.assertEqual(resolve_frontend_dist_dir(), expected_source)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meipass_dir = root / "meipass"
            exe_dir = root / "exe_dir"
            meipass_dist = meipass_dir / "frontend" / "dist"
            exe_dist = exe_dir / "frontend" / "dist"
            meipass_dist.mkdir(parents=True)
            exe_dist.mkdir(parents=True)
            (meipass_dist / "index.html").write_text("<html>meipass</html>", encoding="utf-8")
            (exe_dist / "index.html").write_text("<html>exe</html>", encoding="utf-8")
            exe_path = exe_dir / "Prompter.exe"

            # Prefer _MEIPASS/frontend/dist when present
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", str(meipass_dir), create=True),
                patch.object(sys, "executable", str(exe_path)),
            ):
                self.assertEqual(resolve_frontend_dist_dir(), meipass_dist)
                runtime = self._make_runtime(tmp)
                app = create_app(runtime=runtime)
                with TestClient(app) as client:
                    res = client.get("/")
                    self.assertEqual(res.status_code, 200)
                    self.assertIn("meipass", res.text)

            # Fall back to executable dir /frontend/dist when _MEIPASS is absent
            with (
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "_MEIPASS", None, create=True),
                patch.object(sys, "executable", str(exe_path)),
            ):
                self.assertEqual(resolve_frontend_dist_dir(), exe_dist.resolve())

    def test_remote_prewarm_reused_across_start_stop_and_closed_on_shutdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(
                transcription_mode="remote",
                remote_whisper_url="http://127.0.0.1:8766",
                remote_whisper_model="large-v3-turbo",
                remote_whisper_api_key="tok",
                remote_ssh_enabled=True,
                remote_ssh_host="user@rtx3090",
                remote_ssh_port=22,
                remote_ssh_local_port=8766,
                remote_ssh_remote_port=8766,
                remote_ssh_start_command="",
            )

            prewarmed_model = MagicMock()
            prewarmed_model.base_url = "http://127.0.0.1:8766"
            prewarmed_model.api_key = "tok"
            prewarmed_model.ssh_enabled = True
            prewarmed_model.ssh_host = "user@rtx3090"
            prewarmed_model.ssh_port = 22
            prewarmed_model.ssh_local_port = 8766
            prewarmed_model.ssh_remote_port = 8766
            prewarmed_model.ssh_start_command = ""
            prewarmed_model.ssh_dir = ""
            prewarmed_model._closed = False
            prewarmed_model.probe_health.return_value = {
                "ok": True,
                "latency_ms": 4.2,
                "model": "large-v3-turbo",
                "device": "cuda",
                "gpu_name": "NVIDIA GeForce RTX 3090",
                "model_dir": "/models",
                "error": None,
            }

            factory_calls = 0

            def fake_model_factory(_cfg, _lm):
                nonlocal factory_calls
                factory_calls += 1
                return prewarmed_model

            class _FakeTranscriberWithModel(_FakeTranscriber):
                def __init__(self, **kwargs) -> None:
                    super().__init__(**kwargs)
                    self.audio_model = kwargs.get("model")

            bus = EventBus()
            lm = LogManager(event_bus=bus, emit_to_stdlib=False)
            runtime = ServerRuntime(
                config=cfg,
                config_path=Path(tmp) / "config.json",
                event_bus=bus,
                log_manager=lm,
                session_store=SessionStore(event_bus=bus),
                responder=_FakeResponder(),
                speaker_recorder_factory=lambda _c, _l: _FakeRecorder("spk"),
                mic_recorder_factory=lambda _c, _l: _FakeRecorder("mic"),
                transcriber_model_factory=fake_model_factory,
                transcriber_factory=lambda **kw: _FakeTranscriberWithModel(**kw),
                device_lister=lambda: AudioDevicesResponse(inputs=[], loopbacks=[]),
            )

            self.assertIsNotNone(runtime._prewarm_thread)
            runtime._prewarm_thread.join(timeout=2.0)
            self.assertEqual(factory_calls, 1)
            self.assertIs(runtime._prewarmed_remote_model, prewarmed_model)

            # test_remote_transcriber reuses pre-warmed model
            probe_res = runtime.test_remote_transcriber()
            self.assertTrue(probe_res.ok)
            self.assertEqual(probe_res.gpu_name, "NVIDIA GeForce RTX 3090")
            prewarmed_model.probe_health.assert_called_once()
            self.assertEqual(factory_calls, 1)

            # start_recording reuses pre-warmed model, stop_recording keeps it alive
            runtime.start_recording()
            self.assertEqual(factory_calls, 1)
            self.assertIs(runtime.transcriber.audio_model, prewarmed_model)
            runtime.stop_recording()
            prewarmed_model.close.assert_not_called()

            # Second start/stop cycle still reuses it
            runtime.start_recording()
            self.assertEqual(factory_calls, 1)
            runtime.stop_recording()
            prewarmed_model.close.assert_not_called()

            # shutdown closes the pre-warmed model
            runtime.shutdown()
            prewarmed_model.close.assert_called_once()

    def test_remote_prewarm_invalidated_on_remote_config_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(
                transcription_mode="remote",
                remote_whisper_url="http://127.0.0.1:8766",
                remote_whisper_model="large-v3-turbo",
                remote_ssh_enabled=True,
                remote_ssh_host="user@rtx3090",
            )
            models = [MagicMock(_closed=False), MagicMock(_closed=False)]
            idx = 0

            def fake_factory(_cfg, _lm):
                nonlocal idx
                m = models[idx]
                idx += 1
                return m

            bus = EventBus()
            runtime = ServerRuntime(
                config=cfg,
                config_path=Path(tmp) / "config.json",
                event_bus=bus,
                log_manager=LogManager(event_bus=bus, emit_to_stdlib=False),
                session_store=SessionStore(event_bus=bus),
                responder=_FakeResponder(),
                speaker_recorder_factory=lambda _c, _l: _FakeRecorder("spk"),
                mic_recorder_factory=lambda _c, _l: _FakeRecorder("mic"),
                transcriber_model_factory=fake_factory,
                transcriber_factory=lambda **kw: _FakeTranscriber(**kw),
                device_lister=lambda: AudioDevicesResponse(inputs=[], loopbacks=[]),
            )
            runtime._prewarm_thread.join(timeout=2.0)
            self.assertIs(runtime._prewarmed_remote_model, models[0])

            runtime.update_config(ConfigUpdateRequest(remote_whisper_model="large-v3"))
            models[0].close.assert_called_once()
            runtime._prewarm_thread.join(timeout=2.0)
            self.assertIs(runtime._prewarmed_remote_model, models[1])

            runtime.shutdown()
            models[1].close.assert_called_once()

    def test_prompt_profiles_switch_and_update_syncs_responder_live(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            responder = _FakeResponder()
            runtime = self._make_runtime(tmp, responder=responder)
            client = TestClient(create_app(runtime))

            # 1. Switch to built-in 'student' profile
            resp = client.put("/api/config", json={"active_prompt_profile_id": "student"})
            self.assertEqual(resp.status_code, 200)
            cfg = resp.json()["config"]
            self.assertEqual(cfg["active_prompt_profile_id"], "student")
            self.assertEqual(cfg["interview_system_prompt"], DEFAULT_STUDENT_INTERVIEW_PROMPT)
            self.assertEqual(cfg["chat_system_prompt"], DEFAULT_STUDENT_CHAT_PROMPT)
            self.assertEqual(responder.system_prompt, DEFAULT_STUDENT_INTERVIEW_PROMPT)
            self.assertEqual(responder.chat_system_prompt, DEFAULT_STUDENT_CHAT_PROMPT)

            # 2. Create custom profile and switch to it in one request
            custom_profile = {
                "id": "custom-math",
                "name": "Математика",
                "description": "Розв'язання задач",
                "interview_system_prompt": "Custom interview prompt",
                "chat_system_prompt": "Custom chat prompt",
                "is_builtin": False,
            }
            resp = client.put(
                "/api/config",
                json={
                    "active_prompt_profile_id": "custom-math",
                    "prompt_profiles": [custom_profile],
                },
            )
            self.assertEqual(resp.status_code, 200)
            cfg = resp.json()["config"]
            self.assertEqual(cfg["active_prompt_profile_id"], "custom-math")
            self.assertEqual([p["id"] for p in cfg["prompt_profiles"]], ["technical-interview", "student", "custom-math"])
            self.assertEqual(cfg["interview_system_prompt"], "Custom interview prompt")
            self.assertEqual(cfg["chat_system_prompt"], "Custom chat prompt")
            self.assertEqual(responder.system_prompt, "Custom interview prompt")
            self.assertEqual(responder.chat_system_prompt, "Custom chat prompt")

            # 3. Update active profile prompts in prompt_profiles without explicit overrides
            updated_custom = {**custom_profile, "chat_system_prompt": "Updated custom chat prompt"}
            resp = client.put("/api/config", json={"prompt_profiles": [updated_custom]})
            self.assertEqual(resp.status_code, 200)
            cfg = resp.json()["config"]
            self.assertEqual(cfg["chat_system_prompt"], "Updated custom chat prompt")
            self.assertEqual(responder.chat_system_prompt, "Updated custom chat prompt")

            # 4. Explicit override alongside active_prompt_profile_id keeps the explicit override
            resp = client.put(
                "/api/config",
                json={
                    "active_prompt_profile_id": "technical-interview",
                    "interview_system_prompt": "Explicit override interview prompt",
                },
            )
            self.assertEqual(resp.status_code, 200)
            cfg = resp.json()["config"]
            self.assertEqual(cfg["active_prompt_profile_id"], "technical-interview")
            self.assertEqual(cfg["interview_system_prompt"], "Explicit override interview prompt")
            self.assertEqual(responder.system_prompt, "Explicit override interview prompt")

    def test_api_keys_and_responder_provider_switching_in_server_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            created_providers: list[tuple[str, str, str]] = []

            def responder_factory(cfg: AppConfig, _lm, _bus):
                created_providers.append(
                    (cfg.responder_provider, cfg.gemini_api_key, cfg.anthropic_api_key)
                )
                return _FakeResponder()

            runtime = self._make_runtime(tmp)
            runtime._responder_factory = responder_factory
            runtime.responder = None
            app = create_app(runtime=runtime)
            client = TestClient(app)

            state = client.get("/api/state").json()
            self.assertIn("available_claude_models", state)
            self.assertIn("claude-sonnet-4-5", state["available_claude_models"])
            self.assertEqual(state["config"]["responder_provider"], "gemini")

            # Initialize responder lazily via chat or _ensure_responder
            first_responder = runtime._ensure_responder()
            self.assertEqual(len(created_providers), 1)

            # Switch responder_provider to claude -> recreates responder
            resp = client.put(
                "/api/config",
                json={
                    "responder_provider": "claude",
                    "anthropic_api_key": "sk-ant-test",
                    "gemini_api_key": "AIza-test",
                    "openai_api_key": "sk-oai-test",
                    "claude_responder_models": ["claude-opus-4-1", "claude-sonnet-4-5"],
                },
            )
            self.assertEqual(resp.status_code, 200)
            cfg = resp.json()["config"]
            self.assertEqual(cfg["responder_provider"], "claude")
            self.assertEqual(cfg["anthropic_api_key"], "••••test")
            self.assertEqual(cfg["gemini_api_key"], "••••test")
            self.assertEqual(cfg["openai_api_key"], "••••test")
            self.assertEqual(runtime.config.anthropic_api_key, "sk-ant-test")
            self.assertEqual(runtime.config.gemini_api_key, "AIza-test")
            self.assertEqual(cfg["claude_responder_models"], ["claude-opus-4-1", "claude-sonnet-4-5"])
            self.assertEqual(len(created_providers), 2)
            self.assertIsNot(runtime.responder, first_responder)
            self.assertEqual(created_providers[-1], ("claude", "AIza-test", "sk-ant-test"))

            # Updating anthropic_api_key alone also recreates responder
            second_responder = runtime.responder
            resp = client.put("/api/config", json={"anthropic_api_key": "sk-ant-new"})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(len(created_providers), 3)
            self.assertIsNot(runtime.responder, second_responder)

            # Updating gemini_api_key while recording emits pipeline restart warning
            client.post("/api/recording/start")
            resp = client.put("/api/config", json={"gemini_api_key": "AIza-updated"})
            self.assertEqual(resp.status_code, 200)
            logs_text = runtime.log_manager.get_all_logs_text()
            self.assertIn("gemini_api_key", logs_text)
            client.post("/api/recording/stop")


class TestServerSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.runtime = ServerRuntime(
            config=AppConfig(),
            config_path=Path(self._tmp.name) / "config.json",
            event_bus=EventBus(),
            log_manager=LogManager(),
            session_store=SessionStore(),
            responder=_FakeResponder(),
            device_lister=lambda: AudioDevicesResponse(),
        )
        self.app = create_app(
            runtime=self.runtime,
            frontend_dist_dir=Path(self._tmp.name) / "missing-dist",
            auth_token="secret-token",
        )
        self.addCleanup(self.runtime.shutdown)

    def test_token_stored_and_generated(self) -> None:
        self.assertEqual(self.app.state.auth_token, "secret-token")
        self.assertEqual(self.runtime.auth_token, "secret-token")
        other = create_app(runtime=self.runtime, frontend_dist_dir=Path(self._tmp.name) / "x")
        self.assertGreaterEqual(len(other.state.auth_token), 32)

    def test_api_requires_token(self) -> None:
        raw = _BaseTestClient(self.app, base_url="http://127.0.0.1")
        for method, path in (("get", "/api/state"), ("get", "/api/health"), ("post", "/api/session/clear")):
            resp = getattr(raw, method)(path)
            self.assertEqual(resp.status_code, 401, path)
            self.assertIn("detail", resp.json())
        bad = raw.get("/api/state", headers={"X-Prompter-Token": "nope"})
        self.assertEqual(bad.status_code, 401)
        ok = raw.get("/api/state", headers={"X-Prompter-Token": "secret-token"})
        self.assertEqual(ok.status_code, 200)

    def test_cors_preflight_is_not_blocked(self) -> None:
        raw = _BaseTestClient(self.app, base_url="http://127.0.0.1")
        resp = raw.options(
            "/api/state",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-prompter-token",
            },
        )
        self.assertEqual(resp.status_code, 200)

    def test_bad_host_rejected(self) -> None:
        raw = _BaseTestClient(self.app, base_url="http://evil.example")
        resp = raw.get("/api/state", headers={"X-Prompter-Token": "secret-token"})
        self.assertEqual(resp.status_code, 400)
        good = _BaseTestClient(self.app, base_url="http://127.0.0.1:8765")
        self.assertEqual(
            good.get("/api/state", headers={"X-Prompter-Token": "secret-token"}).status_code, 200
        )

    def test_websocket_requires_token_and_local_origin(self) -> None:
        from starlette.websockets import WebSocketDisconnect

        raw = _BaseTestClient(self.app, base_url="http://127.0.0.1")
        # The server accepts first, then closes with 4401 and sends no events.
        with self.assertRaises(WebSocketDisconnect) as ctx:
            with raw.websocket_connect("ws://127.0.0.1/ws") as ws:
                ws.receive_json()
        self.assertEqual(ctx.exception.code, 4401)
        with self.assertRaises(WebSocketDisconnect) as ctx:
            with raw.websocket_connect("ws://127.0.0.1/ws?token=wrong") as ws:
                ws.receive_json()
        self.assertEqual(ctx.exception.code, 4401)
        with self.assertRaises(WebSocketDisconnect) as ctx:
            with raw.websocket_connect(
                "ws://127.0.0.1/ws?token=secret-token", headers={"Origin": "http://evil.example"}
            ) as ws:
                ws.receive_json()
        self.assertEqual(ctx.exception.code, 4401)
        with raw.websocket_connect(
            "ws://127.0.0.1/ws?token=secret-token", headers={"Origin": "http://localhost:5173"}
        ) as ws:
            ws.send_text("ping")
            self.assertEqual(ws.receive_json(), {"type": "pong"})

    def test_ui_theme_put_roundtrip_and_normalized(self) -> None:
        client = TestClient(self.app)
        self.assertEqual(client.get("/api/state").json()["config"]["ui_theme"], "dark")
        resp = client.put("/api/config", json={"ui_theme": "light"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["config"]["ui_theme"], "light")
        self.assertEqual(client.get("/api/state").json()["config"]["ui_theme"], "light")
        resp = client.put("/api/config", json={"ui_theme": "neon"})
        self.assertEqual(resp.json()["config"]["ui_theme"], "dark")

    def test_keys_masked_and_roundtrip(self) -> None:
        client = TestClient(self.app)
        self.runtime.config.gemini_api_key = "AIza-abcdef1234"
        self.runtime.config.remote_whisper_api_key = "rw-9999"
        cfg = client.get("/api/state").json()["config"]
        self.assertEqual(cfg["gemini_api_key"], "••••1234")
        self.assertEqual(cfg["remote_whisper_api_key"], "••••9999")
        self.assertEqual(cfg["openai_api_key"], "")
        self.assertNotIn("AIza-abcdef1234", client.get("/api/state").text)

        resp = client.put(
            "/api/config",
            json={"gemini_api_key": cfg["gemini_api_key"], "remote_whisper_api_key": cfg["remote_whisper_api_key"]},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.runtime.config.gemini_api_key, "AIza-abcdef1234")
        self.assertEqual(self.runtime.config.remote_whisper_api_key, "rw-9999")
        self.assertEqual(resp.json()["config"]["gemini_api_key"], "••••1234")

        resp = client.put("/api/config", json={"gemini_api_key": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.runtime.config.gemini_api_key, "")
        self.assertEqual(resp.json()["config"]["gemini_api_key"], "")


if __name__ == "__main__":
    unittest.main()
