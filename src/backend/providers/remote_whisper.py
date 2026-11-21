"""Remote faster-whisper transcription provider with optional managed SSH tunnel."""

from __future__ import annotations

from pathlib import Path
import subprocess
import time
from typing import Any, Callable

import httpx

from backend.core.config import (
    DEFAULT_TRANSCRIPTION_LANGUAGE,
    DEFAULT_WHISPER_INITIAL_PROMPT,
)
from backend.core.logging import LogManager
from backend.providers.base import emit_log, emit_status


def _build_auth_headers(api_key: str | None) -> dict[str, str]:
    token = (api_key or "").strip()
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def _read_proc_stderr(proc: Any) -> str:
    """Safely read and decode stderr from a terminated subprocess."""
    if getattr(proc, "stderr", None) is None:
        return ""
    try:
        raw_err = proc.stderr.read()
        return (
            raw_err.decode("utf-8", errors="replace").strip()
            if isinstance(raw_err, bytes)
            else str(raw_err).strip()
        )
    except Exception:
        return ""


def probe_remote_whisper_health(
    base_url: str,
    api_key: str = "",
    timeout: float = 5.0,
    client: Any = None,
) -> dict[str, Any]:
    """Probe GET /health on a remote Whisper server and return normalized diagnostics."""
    normalized_url = (base_url or "").strip().rstrip("/")
    if not normalized_url:
        return {
            "ok": False,
            "latency_ms": None,
            "model": None,
            "device": None,
            "gpu_name": None,
            "model_dir": None,
            "error": "URL віддаленого сервера не вказано.",
        }

    headers = _build_auth_headers(api_key)
    owns_client = client is None
    active_client = client or httpx.Client(
        base_url=normalized_url,
        timeout=timeout,
        headers=headers,
    )
    t0 = time.perf_counter()
    try:
        response = active_client.get("/health", headers=headers)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            payload = {}
        return {
            "ok": True,
            "latency_ms": latency_ms,
            "model": payload.get("model"),
            "device": payload.get("device"),
            "gpu_name": payload.get("gpu_name"),
            "model_dir": payload.get("model_dir"),
            "error": None,
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "latency_ms": latency_ms,
            "model": None,
            "device": None,
            "gpu_name": None,
            "model_dir": None,
            "error": str(exc),
        }
    finally:
        if owns_client:
            try:
                active_client.close()
            except Exception:
                pass


class RemoteWhisperTranscriber:
    """Speech-to-text provider calling a remote faster-whisper HTTP API (optionally via SSH tunnel)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8766",
        model: str = "large-v3-turbo",
        api_key: str = "",
        language: str = DEFAULT_TRANSCRIPTION_LANGUAGE,
        initial_prompt: str = DEFAULT_WHISPER_INITIAL_PROMPT,
        beam_size: int = 1,
        vad_filter: bool = True,
        timeout: float = 30.0,
        ssh_enabled: bool = False,
        ssh_host: str = "",
        ssh_port: int = 22,
        ssh_local_port: int = 8766,
        ssh_remote_port: int = 8766,
        ssh_start_command: str = "",
        ssh_ready_timeout: float = 25.0,
        ssh_poll_interval: float = 0.5,
        log_manager: LogManager | None = None,
        client: Any = None,
        popen_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.base_url = (base_url or "http://127.0.0.1:8766").strip().rstrip("/")
        self.model = (model or "large-v3-turbo").strip()
        self.api_key = (api_key or "").strip()
        self.language = language
        self.initial_prompt = initial_prompt
        self.beam_size = int(beam_size)
        self.vad_filter = bool(vad_filter)
        self.timeout = float(timeout)

        self.ssh_enabled = bool(ssh_enabled)
        self.ssh_host = (ssh_host or "").strip()
        self.ssh_port = int(ssh_port)
        self.ssh_local_port = int(ssh_local_port)
        self.ssh_remote_port = int(ssh_remote_port)
        self.ssh_start_command = (ssh_start_command or "").strip()
        self.ssh_ready_timeout = max(0.5, float(ssh_ready_timeout))
        self.ssh_poll_interval = max(0.05, float(ssh_poll_interval))

        self._log_manager = log_manager
        self._popen_factory = popen_factory or subprocess.Popen
        self._ssh_process: Any = None
        self._owns_client = client is None
        self._client: Any = (
            client
            if client is not None
            else httpx.Client(
                base_url=self.base_url,
                timeout=self.timeout,
                headers=_build_auth_headers(self.api_key),
            )
        )
        self._closed = False

        try:
            if self.ssh_enabled:
                self._start_ssh_tunnel()
                if self.ssh_start_command:
                    self._wait_for_remote_ready()
        except Exception:
            self.close()
            raise

        emit_status(self._log_manager, "whisper", f"Готовий (Remote: {self.model})", "ok")
        emit_log(
            self._log_manager,
            "INFO",
            "RemoteWhisper",
            f"Ініціалізовано віддалений Whisper ({self.base_url}, модель={self.model}).",
        )

    def _start_ssh_tunnel(self) -> None:
        if not self.ssh_host:
            emit_status(self._log_manager, "whisper", "Помилка SSH-тунелю", "error")
            raise ValueError("Не вказано SSH-хост (remote_ssh_host) для віддаленого тунелю.")

        if self.ssh_start_command:
            cmd = [
                "ssh",
                "-L",
                f"{self.ssh_local_port}:127.0.0.1:{self.ssh_remote_port}",
                "-p",
                str(self.ssh_port),
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ServerAliveInterval=15",
                self.ssh_host,
                self.ssh_start_command,
            ]
        else:
            cmd = [
                "ssh",
                "-N",
                "-L",
                f"{self.ssh_local_port}:127.0.0.1:{self.ssh_remote_port}",
                self.ssh_host,
                "-p",
                str(self.ssh_port),
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ServerAliveInterval=15",
            ]
        emit_status(self._log_manager, "whisper", f"Запуск SSH-тунелю до {self.ssh_host}...", "busy")
        proc = self._popen_factory(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self._ssh_process = proc

        returncode = proc.poll()
        if returncode is not None:
            stderr_text = _read_proc_stderr(proc)
            self._ssh_process = None
            emit_status(self._log_manager, "whisper", "Помилка SSH-тунелю", "error")
            detail = f": {stderr_text}" if stderr_text else ""
            raise RuntimeError(f"SSH-тунель завершився з кодом {returncode}{detail}")

        emit_log(
            self._log_manager,
            "INFO",
            "RemoteWhisper",
            f"SSH-тунель активний: 127.0.0.1:{self.ssh_local_port} -> {self.ssh_host}:{self.ssh_remote_port}.",
        )

    def _wait_for_remote_ready(self) -> None:
        """Poll GET /health until the auto-started remote Whisper server responds or SSH exits."""
        emit_status(self._log_manager, "whisper", "Очікування запуску віддаленого Whisper...", "busy")
        emit_log(
            self._log_manager,
            "INFO",
            "RemoteWhisper",
            f"Очікування готовності віддаленого сервера (до {self.ssh_ready_timeout:.0f}с)...",
        )
        deadline = time.monotonic() + self.ssh_ready_timeout
        last_error = "невідома помилка"

        while True:
            proc = self._ssh_process
            if proc is not None:
                returncode = proc.poll()
                if returncode is not None:
                    stderr_text = _read_proc_stderr(proc)
                    emit_status(self._log_manager, "whisper", "Помилка запуску віддаленого Whisper", "error")
                    detail = f": {stderr_text}" if stderr_text else ""
                    raise RuntimeError(f"Віддалена SSH-команда завершилася з кодом {returncode}{detail}")

            health = self.probe_health(timeout=min(2.0, self.timeout))
            if health.get("ok"):
                emit_log(
                    self._log_manager,
                    "INFO",
                    "RemoteWhisper",
                    f"Віддалений сервер готовий (модель={health.get('model')}, пристрій={health.get('device')}).",
                )
                return

            last_error = str(health.get("error") or "сервер не відповідає")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(self.ssh_poll_interval, remaining))

        emit_status(self._log_manager, "whisper", "Таймаут очікування віддаленого Whisper", "error")
        raise RuntimeError(
            f"Віддалений Whisper не відповів на /health протягом {self.ssh_ready_timeout:.0f}с: {last_error}"
        )

    def probe_health(self, timeout: float = 5.0) -> dict[str, Any]:
        """Check GET /health on the configured remote Whisper server."""
        return probe_remote_whisper_health(
            self.base_url,
            api_key=self.api_key,
            timeout=timeout,
            client=self._client,
        )

    def get_transcription(self, wav_file_path: str) -> str:
        """Send a WAV file to POST /transcribe and return recognized text."""
        if self._closed or self._client is None:
            return ""
        path = Path(wav_file_path)
        if not path.is_file():
            return ""
        try:
            audio_bytes = path.read_bytes()
            if not audio_bytes:
                return ""
            response = self._client.post(
                "/transcribe",
                files={"file": (path.name, audio_bytes, "audio/wav")},
                data={
                    "model": self.model,
                    "language": self.language,
                    "initial_prompt": self.initial_prompt,
                    "beam_size": str(self.beam_size),
                    "vad_filter": "true" if self.vad_filter else "false",
                },
                headers=_build_auth_headers(self.api_key),
            )
            response.raise_for_status()
            payload = response.json()
            return str(payload.get("text", "") or "").strip()
        except Exception as exc:
            emit_log(
                self._log_manager,
                "ERROR",
                "RemoteWhisper",
                f"Помилка віддаленої транскрибації: {exc}",
            )
            return ""

    def close(self) -> None:
        """Close HTTP connection pool and terminate managed SSH tunnel if running."""
        if self._closed:
            return
        self._closed = True

        if self._owns_client and self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            finally:
                self._client = None

        proc = self._ssh_process
        self._ssh_process = None
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3.0)
                    except Exception:
                        proc.kill()
                        try:
                            proc.wait(timeout=1.0)
                        except Exception:
                            pass
            except Exception:
                pass

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
