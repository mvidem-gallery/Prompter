from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

_SRC_DIR = str(Path(__file__).resolve().parents[2] / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from fastapi.testclient import TestClient as _BaseTestClient

from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_SESSION
from backend.core.logging import LogManager
from backend.providers.base import StreamChunk
from backend.providers.gemini import GeminiResponder
from backend.server.app import ServerRuntime, create_app
from backend.server.schemas import AudioDevicesResponse
from backend.session.context_files import (
    MAX_CONTEXT_FILE_BYTES,
    ContextFileError,
    ContextFileStore,
    sanitize_filename,
)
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


class _FakeTypes:
    class Part:
        @staticmethod
        def from_bytes(*, data: bytes, mime_type: str) -> dict:
            return {"part_bytes": data, "mime_type": mime_type}

    class GenerateContentConfig:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

    class ThinkingLevel:
        MINIMAL = "MINIMAL"

    class ThinkingConfig:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs


class _FakeChunk:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeModels:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def generate_content_stream(self, *, model: str, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        yield _FakeChunk("Відповідь з урахуванням файлів.")


class _FakeClient:
    def __init__(self) -> None:
        self.models = _FakeModels()


class _FakeResponder:
    def __init__(self) -> None:
        self.active_model = "gemini-3.5-flash-lite"
        self.models = ("gemini-3.5-flash-lite",)
        self.auto_respond = True
        self.response_interval = 1.0
        self.calls: list[dict] = []

    def set_active_model(self, model_name: str | None) -> str:
        self.active_model = (model_name or "").strip() or "gemini-3.5-flash-lite"
        return self.active_model

    def set_auto_respond(self, enabled: bool) -> None:
        self.auto_respond = bool(enabled)

    def update_response_interval(self, interval: float) -> None:
        self.response_interval = float(interval)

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
                "history": history,
                "transcript_context": transcript_context,
                "system_prompt": system_prompt,
                "context_files": list(context_files or []),
            }
        )
        yield StreamChunk(
            text="Готово.",
            model_name=self.active_model,
            ttft_seconds=0.05,
            is_final=True,
        )


def _wait_until(predicate, timeout: float = 2.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for condition.")


class ContextFileStoreTests(unittest.TestCase):
    def test_sanitize_filename_strips_paths_and_unsafe_chars(self) -> None:
        self.assertEqual(sanitize_filename("../../etc/passwd"), "passwd")
        self.assertEqual(sanitize_filename(r"C:\fakepath\my:file?.py"), "my_file_.py")
        self.assertEqual(sanitize_filename("   "), "context.txt")

    def test_add_text_and_multimodal_files_and_toggle_remove(self) -> None:
        store = ContextFileStore()
        py_file = store.add_file("src/app.py", b"print('hi')\n", "text/x-python")
        pdf_file = store.add_file("resume.PDF", b"%PDF-1.4\n", "application/octet-stream")
        jpg_file = store.add_file("photo.jpeg", b"\xff\xd8\xff", "image/jpeg")

        self.assertFalse(py_file.is_multimodal)
        self.assertEqual(py_file.name, "app.py")
        self.assertEqual(py_file.text_content, "print('hi')\n")
        self.assertTrue(py_file.enabled)

        self.assertTrue(pdf_file.is_multimodal)
        self.assertEqual(pdf_file.mime_type, "application/pdf")
        self.assertEqual(pdf_file.raw_bytes, b"%PDF-1.4\n")

        self.assertTrue(jpg_file.is_multimodal)
        self.assertEqual(jpg_file.mime_type, "image/jpeg")

        store.set_enabled(pdf_file.id, False)
        enabled_ids = [f.id for f in store.get_enabled_files()]
        self.assertEqual(enabled_ids, [py_file.id, jpg_file.id])

        self.assertTrue(store.remove_file(py_file.id))
        self.assertFalse(store.remove_file("missing"))
        self.assertEqual(len(store.list_files()), 2)

        removed = store.clear()
        self.assertEqual(removed, 2)
        self.assertEqual(store.list_files(), [])

    def test_rejects_oversized_and_binary_non_utf8_files(self) -> None:
        store = ContextFileStore()
        with self.assertRaises(ContextFileError) as oversized_ctx:
            store.add_file("huge.txt", b"a" * (MAX_CONTEXT_FILE_BYTES + 1))
        self.assertEqual(oversized_ctx.exception.status_code, 413)

        with self.assertRaises(ContextFileError) as binary_ctx:
            store.add_file("archive.bin", b"\x00\xff\xfe\x80")
        self.assertEqual(binary_ctx.exception.status_code, 400)


class GeminiContextInjectionTests(unittest.TestCase):
    def test_send_chat_message_stream_injects_enabled_text_and_multimodal_files(self) -> None:
        client = _FakeClient()
        event_bus = EventBus()
        log_manager = LogManager(event_bus=event_bus)
        responder = GeminiResponder(
            client=client,
            types_module=_FakeTypes,
            log_manager=log_manager,
            event_bus=event_bus,
        )

        store = ContextFileStore()
        text_file = store.add_file("notes.md", "# Title\nBody".encode("utf-8"), "text/markdown")
        pdf_file = store.add_file("spec.pdf", b"%PDF-1.7", "application/pdf")
        disabled_file = store.add_file("ignored.txt", b"should not appear", "text/plain")
        store.set_enabled(disabled_file.id, False)

        chunks = list(
            responder.send_chat_message_stream(
                message="Проаналізуй файли",
                context_files=store.list_files(),
            )
        )
        self.assertEqual(chunks[-1].text, "Відповідь з урахуванням файлів.")
        self.assertEqual(len(client.models.calls), 1)

        sent_contents = client.models.calls[0]["contents"]
        user_parts = sent_contents[-1]["parts"]
        self.assertIn("[Attached File: notes.md]\n# Title\nBody\n[/Attached File]", user_parts[0]["text"])
        self.assertNotIn("should not appear", user_parts[0]["text"])
        self.assertIn("Проаналізуй файли", user_parts[0]["text"])
        self.assertEqual(len(user_parts), 2)
        self.assertEqual(user_parts[1], {"part_bytes": b"%PDF-1.7", "mime_type": "application/pdf"})


class ServerContextFilesApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.config_path = Path(self._tmpdir.name) / "config.json"
        self.event_bus = EventBus()
        self.log_manager = LogManager(event_bus=self.event_bus)
        self.session_store = SessionStore(event_bus=self.event_bus)
        self.responder = _FakeResponder()
        self.runtime = ServerRuntime(
            config=AppConfig(),
            config_path=self.config_path,
            event_bus=self.event_bus,
            log_manager=self.log_manager,
            session_store=self.session_store,
            responder=self.responder,
            device_lister=lambda: AudioDevicesResponse(),
        )
        self.app = create_app(runtime=self.runtime, frontend_dist_dir=Path(self._tmpdir.name) / "missing_dist")
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.runtime.shutdown()
        self._tmpdir.cleanup()

    def test_upload_list_toggle_delete_and_state_payload(self) -> None:
        upload_resp = self.client.post(
            "/api/context/files",
            files=[
                ("files", ("sub/helper.py", b"def foo(): return 42\n", "text/x-python")),
                ("files", ("diagram.png", b"\x89PNG\r\n\x1a\n", "image/png")),
            ],
        )
        self.assertEqual(upload_resp.status_code, 200)
        uploaded = upload_resp.json()["files"]
        self.assertEqual(len(uploaded), 2)
        self.assertEqual(uploaded[0]["name"], "helper.py")
        self.assertTrue(uploaded[0]["enabled"])
        self.assertEqual(uploaded[1]["mime_type"], "image/png")

        list_resp = self.client.get("/api/context/files")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()["files"]), 2)

        file_id = uploaded[0]["id"]
        patch_resp = self.client.patch(f"/api/context/files/{file_id}", json={"enabled": False})
        self.assertEqual(patch_resp.status_code, 200)
        self.assertFalse(patch_resp.json()["file"]["enabled"])

        state_resp = self.client.get("/api/state")
        self.assertEqual(state_resp.status_code, 200)
        state_files = state_resp.json()["context_files"]
        self.assertEqual(len(state_files), 2)
        self.assertFalse(state_files[0]["enabled"])

        del_resp = self.client.delete(f"/api/context/files/{file_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(len(del_resp.json()["files"]), 1)

        clear_resp = self.client.delete("/api/context/files")
        self.assertEqual(clear_resp.status_code, 200)
        self.assertEqual(clear_resp.json()["files"], [])

    def test_upload_validation_errors_and_404s(self) -> None:
        empty_resp = self.client.post("/api/context/files", data={"foo": "bar"})
        self.assertEqual(empty_resp.status_code, 400)

        bin_resp = self.client.post(
            "/api/context/files",
            files=[("files", ("bad.bin", b"\x00\x01\xff", "application/octet-stream"))],
        )
        self.assertEqual(bin_resp.status_code, 400)

        oversized_resp = self.client.post(
            "/api/context/files",
            files=[("files", ("big.txt", b"x" * (MAX_CONTEXT_FILE_BYTES + 1), "text/plain"))],
        )
        self.assertEqual(oversized_resp.status_code, 413)

        self.assertEqual(self.client.patch("/api/context/files/missing", json={"enabled": False}).status_code, 404)
        self.assertEqual(self.client.delete("/api/context/files/missing").status_code, 404)

    def test_ws_receives_context_files_updated_and_chat_injects_enabled_files(self) -> None:
        with self.client.websocket_connect(self.client.ws_path) as ws:
            up = self.client.post(
                "/api/context/files",
                files=[
                    ("files", ("a.txt", b"alpha", "text/plain")),
                    ("files", ("b.txt", b"beta", "text/plain")),
                ],
            )
            self.assertEqual(up.status_code, 200)
            frame = ws.receive_json()
            self.assertEqual(frame["topic"], TOPIC_SESSION)
            self.assertEqual(frame["payload"]["type"], "context_files_updated")
            self.assertEqual(len(frame["payload"]["context_files"]), 2)

            b_id = up.json()["files"][1]["id"]
            self.client.patch(f"/api/context/files/{b_id}", json={"enabled": False})
            toggle_frame = ws.receive_json()
            self.assertEqual(toggle_frame["topic"], TOPIC_SESSION)
            self.assertEqual(toggle_frame["payload"]["type"], "context_files_updated")

        send_resp = self.client.post("/api/chat/send", json={"message": "Поясни a.txt"})
        self.assertEqual(send_resp.status_code, 200)
        _wait_until(lambda: len(self.responder.calls) >= 1 and not self.runtime.chat_streaming)
        self.assertEqual([f.name for f in self.responder.calls[0]["context_files"]], ["a.txt"])

        regen_resp = self.client.post("/api/chat/regenerate", json={})
        self.assertEqual(regen_resp.status_code, 200)
        _wait_until(lambda: len(self.responder.calls) >= 2 and not self.runtime.chat_streaming)
        self.assertEqual([f.name for f in self.responder.calls[1]["context_files"]], ["a.txt"])


if __name__ == "__main__":
    unittest.main()
