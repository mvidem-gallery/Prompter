"""End-to-end smoke tests for React + FastAPI + WebSocket + pywebview / legacy-tk stack.

Covers:
    1. FastAPI serving built src/frontend/dist/index.html alongside REST (/api/*) and WebSocket (/ws).
    2. Live transcript EventBus -> WebSocket broadcast -> multi-turn AI chat streaming with LaTeX -> session export.
    3. Config persistence (active_responder_model, widget_scales, layout_ratios) via PUT /api/config.
    4. Recording start/stop lifecycle with mocked audio/transcriber/responder factories.
    5. main.py CLI routing for default pywebview launch vs --legacy-tk fallback.
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC_DIR = str(REPO_ROOT / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import main as main_mod
from backend.core.config import AVAILABLE_GEMINI_MODELS, AppConfig
from backend.core.events import EventBus, TOPIC_SESSION, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.base import StreamChunk
from backend.server.app import ServerRuntime, create_app
from backend.server.schemas import AudioDeviceSchema, AudioDevicesResponse
from backend.session.store import SessionStore
from tests.e2e.test_chat_formula_e2e import _build_fake_ctk_module

FRONTEND_DIST = REPO_ROOT / "src" / "frontend" / "dist"


class _StubRecorder:
    def __init__(self, source: str = "stub") -> None:
        self.source = source
        self.stopped = False

    def record_into_queue(self, _q) -> None:
        return

    def stop(self) -> None:
        self.stopped = True


class _StubTranscriber:
    def __init__(self, **_kwargs) -> None:
        self._transcript = "Співрозмовник: Як працює формула води?"

    def transcribe_audio_queue(self, speaker_queue, mic_queue=None, stop_event=None) -> None:
        while stop_event is not None and not stop_event.is_set():
            time.sleep(0.02)

    def get_transcript(self) -> str:
        return self._transcript

    def clear_transcript_data(self) -> None:
        self._transcript = ""


class _StubResponder:
    def __init__(self) -> None:
        self.active_model = "gemini-3.5-flash-lite"
        self.models = AVAILABLE_GEMINI_MODELS
        self.auto_respond = True
        self.response_interval = 2.0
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

    def respond_to_transcriber(self, _transcriber, stop_event=None) -> None:
        while stop_event is not None and not stop_event.is_set():
            time.sleep(0.02)

    def send_chat_message_stream(
        self,
        message: str,
        history=None,
        transcript_context=None,
        cancel_event: threading.Event | None = None,
        system_prompt: str | None = None,
        context_files=None,
    ):
        self.calls.append(
            {
                "message": message,
                "history": list(history or []),
                "transcript_context": transcript_context,
                "system_prompt": system_prompt,
                "context_files": [getattr(cf, "name", str(cf)) for cf in (context_files or [])],
            }
        )
        yield StreamChunk(
            text="Формула води: ",
            model_name=self.active_model,
            ttft_seconds=0.02,
            is_final=False,
        )
        if cancel_event is not None and cancel_event.is_set():
            yield StreamChunk(
                text="Формула води: ",
                model_name=self.active_model,
                ttft_seconds=0.02,
                is_final=True,
                cancelled=True,
            )
            return
        yield StreamChunk(
            text="Формула води: $\\text{H}_2\\text{O}$, а енергія $E = mc^2$.",
            model_name=self.active_model,
            ttft_seconds=0.02,
            is_final=True,
        )


def _fake_device_lister() -> AudioDevicesResponse:
    return AudioDevicesResponse(
        inputs=[
            AudioDeviceSchema(
                index=0,
                name="Stub Mic",
                sample_rate=16000,
                channels=1,
                is_loopback=False,
                is_input=True,
                is_output=False,
            )
        ],
        loopbacks=[
            AudioDeviceSchema(
                index=1,
                name="Stub Loopback",
                sample_rate=48000,
                channels=2,
                is_loopback=True,
                is_input=False,
                is_output=True,
            )
        ],
    )


E2E_TOKEN = "e2e-token"
_E2E_HOSTS = ("testserver", "127.0.0.1", "localhost")


def _make_app(runtime):
    return create_app(
        runtime=runtime,
        frontend_dist_dir=FRONTEND_DIST,
        auth_token=E2E_TOKEN,
        allowed_hosts=_E2E_HOSTS,
    )


def _make_client(app, token: str | None = E2E_TOKEN) -> TestClient:
    headers = {"X-Prompter-Token": token} if token else {}
    return TestClient(app, headers=headers)


class ReactFastApiE2ETests(unittest.TestCase):
    """End-to-end verification of FastAPI + WebSocket + built React dist + main.py."""

    def _make_runtime(self, tmp_dir: str) -> tuple[ServerRuntime, Path, _StubResponder]:
        cfg_path = Path(tmp_dir) / "config.json"
        cfg = AppConfig(
            sessions_dir=str(Path(tmp_dir) / "sessions"),
            include_transcript_context=True,
        )
        cfg.save(cfg_path)
        bus = EventBus()
        log_mgr = LogManager(event_bus=bus, emit_to_stdlib=False)
        store = SessionStore(event_bus=bus)
        responder = _StubResponder()

        runtime = ServerRuntime(
            config=cfg,
            config_path=cfg_path,
            event_bus=bus,
            log_manager=log_mgr,
            session_store=store,
            responder=responder,
            speaker_recorder_factory=lambda _c, _l: _StubRecorder("speaker"),
            mic_recorder_factory=lambda _c, _l: _StubRecorder("mic"),
            transcriber_model_factory=lambda _c, _l: MagicMock(),
            transcriber_factory=lambda **kw: _StubTranscriber(**kw),
            responder_factory=lambda _c, _l, _b: responder,
            device_lister=_fake_device_lister,
        )
        return runtime, cfg_path, responder

    def test_fastapi_serves_built_dist_rest_ws_and_export(self) -> None:
        self.assertTrue(
            (FRONTEND_DIST / "index.html").is_file(),
            "src/frontend/dist/index.html must exist before running E2E tests",
        )
        with tempfile.TemporaryDirectory() as tmp:
            runtime, cfg_path, responder = self._make_runtime(tmp)
            app = _make_app(runtime)

            with _make_client(app) as client:
                # 1. Built React index.html served at /
                root_resp = client.get("/")
                self.assertEqual(root_resp.status_code, 200)
                self.assertIn("text/html", root_resp.headers.get("content-type", ""))
                self.assertIn('<div id="root">', root_resp.text)

                # 2. Health & initial state
                health = client.get("/api/health").json()
                self.assertEqual(health["status"], "ok")
                self.assertFalse(health["recording"])

                state = client.get("/api/state").json()
                self.assertIn("gemini-4-hydrogen", state["available_gemini_models"])
                self.assertEqual(len(state["audio_devices"]["inputs"]), 1)
                self.assertEqual(len(state["audio_devices"]["loopbacks"]), 1)

                # 3. Config update persists widget_scales, layout_ratios, and active_responder_model
                put_resp = client.put(
                    "/api/config",
                    json={
                        "active_responder_model": "gemini-4-hydrogen",
                        "widget_scales": {"chat": 1.25},
                        "layout_ratios": {"transcript_ratio": 0.42},
                    },
                )
                self.assertEqual(put_resp.status_code, 200)
                updated_cfg = put_resp.json()["config"]
                self.assertEqual(updated_cfg["active_responder_model"], "gemini-4-hydrogen")
                self.assertAlmostEqual(updated_cfg["widget_scales"]["chat"], 1.25, places=2)
                self.assertAlmostEqual(updated_cfg["layout_ratios"]["transcript_ratio"], 0.42, places=2)

                reloaded = AppConfig.load(cfg_path)
                self.assertEqual(reloaded.active_responder_model, "gemini-4-hydrogen")

                # 4. WebSocket live transcript + streaming chat with LaTeX
                with client.websocket_connect(f"/ws?token={E2E_TOKEN}") as ws:
                    runtime.event_bus.publish(
                        TOPIC_TRANSCRIPT,
                        {
                            "transcript": "Співрозмовник: [Поясни формулу води]",
                            "entries": [{"speaker": "Співрозмовник", "text": "Поясни формулу води"}],
                        },
                    )
                    transcript_evt = ws.receive_json()
                    self.assertEqual(transcript_evt["topic"], TOPIC_TRANSCRIPT)
                    self.assertIn("Поясни формулу води", transcript_evt["payload"]["transcript"])

                    send_resp = client.post(
                        "/api/chat/send",
                        json={
                            "message": "Запиши формулу води",
                            "include_transcript_context": True,
                        },
                    )
                    self.assertEqual(send_resp.status_code, 200)

                    saw_final_chunk = False
                    deadline = time.time() + 3.0
                    while time.time() < deadline:
                        evt = ws.receive_json()
                        payload = evt.get("payload", {})
                        if (
                            evt.get("topic") == "chat"
                            and payload.get("type") == "chunk"
                            and payload.get("is_final")
                        ):
                            self.assertIn("\\text{H}_2\\text{O}", payload["text"])
                            saw_final_chunk = True
                            break
                    self.assertTrue(saw_final_chunk, "Expected final chat_chunk over WebSocket")

                self.assertEqual(len(responder.calls), 1)
                self.assertIn("Поясни формулу води", responder.calls[0]["transcript_context"] or "")

                # 5. Session export (Markdown & JSON) includes transcript & chat
                md_resp = client.get("/api/session/export?format=md")
                self.assertEqual(md_resp.status_code, 200)
                self.assertIn("Запиши формулу води", md_resp.text)
                self.assertIn("Поясни формулу води", md_resp.text)

                json_resp = client.get("/api/session/export?format=json")
                self.assertEqual(json_resp.status_code, 200)
                exported = json.loads(json_resp.text)
                self.assertGreaterEqual(len(exported.get("chat_messages", [])), 2)

                # 6. Recording start/stop lifecycle
                start_resp = client.post("/api/recording/start")
                self.assertEqual(start_resp.status_code, 200)
                self.assertTrue(start_resp.json()["recording"])

                stop_resp = client.post("/api/recording/stop")
                self.assertEqual(stop_resp.status_code, 200)
                self.assertFalse(stop_resp.json()["recording"])

    def test_ws_forwards_topic_session_events(self) -> None:
        """Verify /ws forwards TOPIC_SESSION events (chat_message_added, chat_cleared, session_cleared)."""
        self.assertTrue(
            (FRONTEND_DIST / "index.html").is_file(),
            "src/frontend/dist/index.html must exist before running E2E tests",
        )
        with tempfile.TemporaryDirectory() as tmp:
            runtime, _cfg_path, _responder = self._make_runtime(tmp)
            app = _make_app(runtime)

            def _wait_for_session_event(ws, expected_type: str, timeout_s: float = 3.0) -> dict:
                deadline = time.time() + timeout_s
                while time.time() < deadline:
                    evt = ws.receive_json()
                    payload = evt.get("payload", {})
                    if evt.get("topic") == TOPIC_SESSION and payload.get("type") == expected_type:
                        return evt
                self.fail(f"Timed out waiting for TOPIC_SESSION event type={expected_type!r}")

            with _make_client(app) as client:
                with client.websocket_connect(f"/ws?token={E2E_TOKEN}") as ws:
                    send_resp = client.post(
                        "/api/chat/send",
                        json={"message": "Тест синхронізації сесії", "include_transcript_context": False},
                    )
                    self.assertEqual(send_resp.status_code, 200)
                    added_evt = _wait_for_session_event(ws, "chat_message_added")
                    self.assertEqual(added_evt["payload"]["role"], "user")

                    clear_chat_resp = client.post("/api/chat/clear")
                    self.assertEqual(clear_chat_resp.status_code, 200)
                    chat_cleared_evt = _wait_for_session_event(ws, "chat_cleared")
                    self.assertIn("session_id", chat_cleared_evt["payload"])

                    clear_session_resp = client.post("/api/session/clear")
                    self.assertEqual(clear_session_resp.status_code, 200)
                    session_cleared_evt = _wait_for_session_event(ws, "session_cleared")
                    self.assertIn("session_id", session_cleared_evt["payload"])

    def test_chat_file_context_api_and_state(self) -> None:
        """Verify POST/PATCH/DELETE /api/context/files, /ws updates, GET /api/state, and chat injection."""
        with tempfile.TemporaryDirectory() as tmp:
            runtime, _cfg_path, responder = self._make_runtime(tmp)
            app = _make_app(runtime)

            def _wait_for_context_event(ws, expected_count: int, timeout_s: float = 3.0) -> dict:
                deadline = time.time() + timeout_s
                while time.time() < deadline:
                    evt = ws.receive_json()
                    payload = evt.get("payload", {})
                    if (
                        evt.get("topic") == TOPIC_SESSION
                        and payload.get("type") == "context_files_updated"
                        and len(payload.get("context_files", [])) == expected_count
                    ):
                        return evt
                self.fail(f"Timed out waiting for context_files_updated with {expected_count} files")

            with _make_client(app) as client:
                with client.websocket_connect(f"/ws?token={E2E_TOKEN}") as ws:
                    # 1. Upload text + PNG context files
                    upload_resp = client.post(
                        "/api/context/files",
                        files=[
                            ("files", ("notes.md", b"# Project Notes\nE=mc^2", "text/markdown")),
                            ("files", ("diagram.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "image/png")),
                        ],
                    )
                    self.assertEqual(upload_resp.status_code, 200)
                    upload_data = upload_resp.json()
                    self.assertTrue(upload_data["ok"])
                    self.assertEqual(len(upload_data["files"]), 2)
                    notes_file = next(f for f in upload_data["files"] if f["name"] == "notes.md")
                    png_file = next(f for f in upload_data["files"] if f["name"] == "diagram.png")
                    self.assertTrue(notes_file["enabled"])
                    self.assertTrue(png_file["enabled"])

                    evt_uploaded = _wait_for_context_event(ws, expected_count=2)
                    self.assertEqual(len(evt_uploaded["payload"]["context_files"]), 2)

                    # 2. Verify GET /api/state reflects uploaded context_files
                    state = client.get("/api/state").json()
                    self.assertEqual(len(state["context_files"]), 2)
                    self.assertEqual(
                        {f["name"] for f in state["context_files"]},
                        {"notes.md", "diagram.png"},
                    )

                    # 3. Mute diagram.png via PATCH /api/context/files/{id}
                    patch_resp = client.patch(
                        f"/api/context/files/{png_file['id']}",
                        json={"enabled": False},
                    )
                    self.assertEqual(patch_resp.status_code, 200)
                    self.assertFalse(patch_resp.json()["file"]["enabled"])
                    _wait_for_context_event(ws, expected_count=2)

                    state_after_patch = client.get("/api/state").json()
                    png_state = next(
                        f for f in state_after_patch["context_files"] if f["id"] == png_file["id"]
                    )
                    self.assertFalse(png_state["enabled"])

                    # 4. Chat send injects only enabled context files (notes.md)
                    send_resp = client.post(
                        "/api/chat/send",
                        json={"message": "Summarize attached notes", "include_transcript_context": False},
                    )
                    self.assertEqual(send_resp.status_code, 200)
                    deadline = time.time() + 3.0
                    while time.time() < deadline:
                        evt = ws.receive_json()
                        if (
                            evt.get("topic") == "chat"
                            and evt.get("payload", {}).get("type") == "chunk"
                            and evt.get("payload", {}).get("is_final")
                        ):
                            break
                    self.assertEqual(len(responder.calls), 1)
                    self.assertEqual(responder.calls[0]["context_files"], ["notes.md"])

                    # 5. Delete notes.md via DELETE /api/context/files/{id}
                    del_resp = client.delete(f"/api/context/files/{notes_file['id']}")
                    self.assertEqual(del_resp.status_code, 200)
                    self.assertEqual(len(del_resp.json()["files"]), 1)
                    self.assertEqual(del_resp.json()["files"][0]["id"], png_file["id"])
                    _wait_for_context_event(ws, expected_count=1)

                    state_after_del = client.get("/api/state").json()
                    self.assertEqual(len(state_after_del["context_files"]), 1)
                    self.assertEqual(state_after_del["context_files"][0]["id"], png_file["id"])

                    # 6. Clear remaining context files
                    clear_resp = client.delete("/api/context/files")
                    self.assertEqual(clear_resp.status_code, 200)
                    self.assertEqual(clear_resp.json()["files"], [])
                    _wait_for_context_event(ws, expected_count=0)

                    state_after_clear = client.get("/api/state").json()
                    self.assertEqual(state_after_clear["context_files"], [])

    def test_api_and_ws_reject_missing_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runtime, _cfg_path, _responder = self._make_runtime(tmp)
            app = _make_app(runtime)

            with _make_client(app, token=None) as client:
                self.assertEqual(client.get("/api/state").status_code, 401)
                self.assertEqual(
                    client.get("/api/state", headers={"X-Prompter-Token": "wrong"}).status_code,
                    401,
                )
                with self.assertRaises(WebSocketDisconnect):
                    with client.websocket_connect("/ws") as ws:
                        ws.receive_json()
                with self.assertRaises(WebSocketDisconnect):
                    with client.websocket_connect("/ws?token=wrong") as ws:
                        ws.receive_json()
                # Sanity: the right token is accepted.
                ok = client.get("/api/state", headers={"X-Prompter-Token": E2E_TOKEN})
                self.assertEqual(ok.status_code, 200)

    def test_main_cli_default_webview_vs_legacy_tk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"

            # Default launch routes to pywebview
            with patch.object(main_mod, "launch_webview_app") as mock_wv, patch.object(
                main_mod, "launch_legacy_tk"
            ) as mock_tk:
                main_mod.main(
                    ["main.py", "--api", "--mic", "--port=8910", "--config", str(cfg_path)]
                )
                mock_wv.assert_called_once()
                mock_tk.assert_not_called()
                cfg_arg, path_arg = mock_wv.call_args.args[:2]
                self.assertEqual(cfg_arg.transcription_mode, "gemini")
                self.assertTrue(cfg_arg.mic_enabled)
                self.assertEqual(path_arg, cfg_path)
                self.assertEqual(mock_wv.call_args.kwargs.get("port"), 8910)

            # --legacy-tk launches CustomTkinter PrompterApp
            fake_ctk = _build_fake_ctk_module()
            with patch.dict(sys.modules, {"customtkinter": fake_ctk}):
                ui_app_mod = importlib.import_module("ui.app")
                try:
                    with patch.object(ui_app_mod, "PrompterApp") as mock_prompter_app:
                        main_mod.main(["main.py", "--legacy-tk", "--config", str(cfg_path)])
                        mock_prompter_app.assert_called_once()
                finally:
                    for mod_name in list(sys.modules.keys()):
                        if (
                            mod_name in ("ui.app", "ui.components")
                            or mod_name.startswith("ui.components.")
                        ):
                            sys.modules.pop(mod_name, None)


if __name__ == "__main__":
    unittest.main()
