"""FastAPI REST + WebSocket server bridge for Prompter."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime
from email.parser import BytesParser
from email.policy import default as email_default_policy
import hmac
import inspect
from pathlib import Path
import queue
import re
import secrets
import sys
import threading
import time
from typing import Any, Callable, Sequence
import uuid

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.audio.devices import list_input_devices, list_loopback_devices
from backend.audio.recorder import DefaultMicRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import AudioTranscriber
from backend.core.config import (
    AVAILABLE_CLAUDE_MODELS,
    AVAILABLE_GEMINI_MODELS,
    AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
    DEFAULT_CLAUDE_RESPONDER_MODELS,
    DEFAULT_PROMPT_PROFILE_ID,
    DEFAULT_RESPONDER_MODELS,
    AppConfig,
    clamp_phrase_overlap_ratio,
    normalize_layout_ratios,
    normalize_model_tuple,
    normalize_prompt_profiles,
    normalize_responder_provider,
    normalize_ui_theme,
    normalize_widget_scales,
)
from backend.core.events import (
    AppEvent,
    EventBus,
    TOPIC_RESPONSE,
    TOPIC_SESSION,
    TOPIC_TRANSCRIPT,
    emit_chat_chunk,
    emit_chat_cleared,
    emit_chat_error,
    emit_chat_message,
)
from backend.core.logging import LogManager
from backend.providers import ResponderProvider, create_responder, create_transcriber
from backend.providers.remote_whisper import (
    RemoteWhisperTranscriber,
    probe_remote_whisper_health,
)
from backend.server.schemas import (
    AudioDeviceSchema,
    AudioDevicesResponse,
    ChatActionResponse,
    ChatRegenerateRequest,
    ChatSendRequest,
    ChatSendResponse,
    ConfigUpdateRequest,
    ConfigUpdateResponse,
    ContextFileMeta,
    ContextFilesResponse,
    ContextFileToggleRequest,
    ContextFileToggleResponse,
    HealthResponse,
    RecordingActionResponse,
    RemoteWhisperTestRequest,
    RemoteWhisperTestResponse,
    SessionClearResponse,
    StateResponse,
)
from backend.server.ws import WebSocketHub
from backend.session.context_files import ContextFile, ContextFileError, ContextFileStore
from backend.session.exporter import export_json, export_markdown, export_text
from backend.session.store import SessionStore

def resolve_frontend_dist_dir() -> Path:
    """Resolve the built frontend/dist directory for source or frozen PyInstaller runs."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            meipass_dist = Path(meipass) / "frontend" / "dist"
            if meipass_dist.is_dir():
                return meipass_dist
        exe_dist = Path(sys.executable).resolve().parent / "frontend" / "dist"
        if exe_dist.is_dir():
            return exe_dist
        if meipass:
            return Path(meipass) / "frontend" / "dist"
        return exe_dist
    return Path(__file__).resolve().parents[2] / "frontend" / "dist"


AUTH_HEADER = "X-Prompter-Token"
WS_CLOSE_UNAUTHORIZED = 4401
ALLOWED_HOSTS: tuple[str, ...] = ("127.0.0.1", "localhost")
_LOCAL_ORIGIN_RE = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$")
SECRET_CONFIG_KEYS: tuple[str, ...] = (
    "gemini_api_key",
    "openai_api_key",
    "anthropic_api_key",
    "remote_whisper_api_key",
)


def mask_secret(value: Any) -> str:
    """Return "" for an unset secret, else a bullet mask plus the last 4 characters."""
    text = str(value or "")
    if not text:
        return ""
    return "••••" + text[-4:]


def mask_config_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Copy a config dict with all secret keys masked for client consumption."""
    masked = dict(data)
    for key in SECRET_CONFIG_KEYS:
        if key in masked:
            masked[key] = mask_secret(masked[key])
    return masked


def _token_matches(expected: str, supplied: str | None) -> bool:
    return supplied is not None and hmac.compare_digest(
        expected.encode("utf-8"), supplied.encode("utf-8")
    )


_DEFAULT_CONFIG_PATH = Path("config.json")
_DEFAULT_FRONTEND_DIST = resolve_frontend_dist_dir()
_AUDIO_PIPELINE_RESTART_FIELDS: tuple[str, ...] = (
    "mic_enabled",
    "mic_device_index",
    "speaker_device_index",
    "transcription_mode",
    "whisper_model_size",
    "remote_whisper_url",
    "remote_whisper_model",
    "remote_whisper_api_key",
    "remote_ssh_enabled",
    "remote_ssh_host",
    "remote_ssh_port",
    "remote_ssh_local_port",
    "remote_ssh_remote_port",
    "remote_ssh_start_command",
    "remote_ssh_dir",
    "gemini_transcriber_model",
    "gemini_api_key",
    "openai_api_key",
    "transcription_language",
)


def _drain_queue(q: queue.Queue[Any]) -> None:
    while True:
        try:
            q.get_nowait()
        except queue.Empty:
            break


async def _parse_multipart_files(
    request: Request,
    field_name: str = "files",
) -> list[tuple[str, bytes, str | None]]:
    """Parse uploaded files from a multipart/form-data request using Python stdlib."""
    content_type = request.headers.get("content-type", "")
    if "multipart/form-data" not in content_type.lower():
        raise HTTPException(status_code=400, detail="Очікується multipart/form-data запит.")
    body = await request.body()
    raw_message = (
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
        + body
    )
    msg = BytesParser(policy=email_default_policy).parsebytes(raw_message)
    if not msg.is_multipart():
        raise HTTPException(status_code=400, detail="Некоректний multipart/form-data запит.")

    uploaded: list[tuple[str, bytes, str | None]] = []
    for part in msg.iter_parts():
        if part.get_content_disposition() != "form-data":
            continue
        if part.get_param("name", header="content-disposition") != field_name:
            continue
        filename = part.get_filename()
        if not filename:
            continue
        payload = part.get_payload(decode=True)
        uploaded.append((filename, payload if payload is not None else b"", part.get_content_type()))
    return uploaded


def _safe_list_devices() -> AudioDevicesResponse:
    inputs: list[AudioDeviceSchema] = []
    loopbacks: list[AudioDeviceSchema] = []
    try:
        inputs = [
            AudioDeviceSchema(
                index=d.index,
                name=d.name,
                sample_rate=d.sample_rate,
                channels=d.channels,
                is_loopback=d.is_loopback,
                is_input=d.is_input,
                is_output=d.is_output,
            )
            for d in list_input_devices()
        ]
    except Exception:
        inputs = []
    try:
        loopbacks = [
            AudioDeviceSchema(
                index=d.index,
                name=d.name,
                sample_rate=d.sample_rate,
                channels=d.channels,
                is_loopback=d.is_loopback,
                is_input=d.is_input,
                is_output=d.is_output,
            )
            for d in list_loopback_devices()
        ]
    except Exception:
        loopbacks = []
    return AudioDevicesResponse(inputs=inputs, loopbacks=loopbacks)


def _remote_model_key(cfg: AppConfig) -> tuple[Any, ...]:
    """Return a hashable key of all settings affecting RemoteWhisperTranscriber."""
    return (
        cfg.transcription_mode,
        (cfg.remote_whisper_url or "").strip().rstrip("/"),
        (cfg.remote_whisper_model or "").strip(),
        (cfg.remote_whisper_api_key or "").strip(),
        cfg.transcription_language,
        cfg.whisper_initial_prompt,
        bool(cfg.remote_ssh_enabled),
        (cfg.remote_ssh_host or "").strip(),
        int(cfg.remote_ssh_port),
        int(cfg.remote_ssh_local_port),
        int(cfg.remote_ssh_remote_port),
        (cfg.remote_ssh_start_command or "").strip(),
        (cfg.remote_ssh_dir or "").strip(),
    )


def _remote_connection_matches(
    model: Any,
    *,
    base_url: str,
    api_key: str,
    ssh_enabled: bool,
    ssh_host: str,
    ssh_port: int,
    ssh_local_port: int,
    ssh_remote_port: int,
    ssh_start_command: str,
    ssh_dir: str = "",
) -> bool:
    """Check whether an existing RemoteWhisperTranscriber matches the given connection settings."""
    if model is None or getattr(model, "_closed", False):
        return False
    if not hasattr(model, "probe_health"):
        return False
    return (
        (getattr(model, "base_url", "") or "").strip().rstrip("/") == (base_url or "").strip().rstrip("/")
        and (getattr(model, "api_key", "") or "").strip() == (api_key or "").strip()
        and bool(getattr(model, "ssh_enabled", False)) == bool(ssh_enabled)
        and (getattr(model, "ssh_host", "") or "").strip() == (ssh_host or "").strip()
        and int(getattr(model, "ssh_port", 22)) == int(ssh_port)
        and int(getattr(model, "ssh_local_port", 8766)) == int(ssh_local_port)
        and int(getattr(model, "ssh_remote_port", 8766)) == int(ssh_remote_port)
        and (getattr(model, "ssh_start_command", "") or "").strip() == (ssh_start_command or "").strip()
        and (getattr(model, "ssh_dir", "") or "").strip() == (ssh_dir or "").strip()
    )


class ServerRuntime:
    """Stateful bridge coordinating EventBus, config, session, audio, and LLM providers."""

    def __init__(
        self,
        config: AppConfig | None = None,
        config_path: str | Path = _DEFAULT_CONFIG_PATH,
        event_bus: EventBus | None = None,
        log_manager: LogManager | None = None,
        session_store: SessionStore | None = None,
        context_file_store: ContextFileStore | None = None,
        ws_hub: WebSocketHub | None = None,
        responder: Any | None = None,
        speaker_recorder_factory: Callable[[AppConfig, LogManager], Any] | None = None,
        mic_recorder_factory: Callable[[AppConfig, LogManager], Any] | None = None,
        transcriber_model_factory: Callable[[AppConfig, LogManager], Any] | None = None,
        transcriber_factory: Callable[..., Any] | None = None,
        responder_factory: Callable[[AppConfig, LogManager, EventBus], Any] | None = None,
        device_lister: Callable[[], AudioDevicesResponse] | None = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.config = config or AppConfig.load(self.config_path)
        self.event_bus = event_bus or EventBus()
        self.log_manager = log_manager or LogManager(event_bus=self.event_bus)
        self.session_store = session_store or SessionStore(event_bus=self.event_bus)
        self.context_files = context_file_store or ContextFileStore()
        self.ws_hub = ws_hub or WebSocketHub()

        self._speaker_recorder_factory = speaker_recorder_factory or (
            lambda cfg, lm: DefaultSpeakerRecorder(config=cfg, log_manager=lm)
        )
        self._mic_recorder_factory = mic_recorder_factory or (
            lambda cfg, lm: DefaultMicRecorder(config=cfg, log_manager=lm)
        )
        self._transcriber_model_factory = transcriber_model_factory or (
            lambda cfg, lm: create_transcriber(mode=cfg.transcription_mode, config=cfg, log_manager=lm)
        )
        self._transcriber_factory = transcriber_factory or AudioTranscriber
        self._responder_factory = responder_factory or self._default_responder_factory
        self._device_lister = device_lister or _safe_list_devices

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._speaker_queue: queue.Queue[Any] = queue.Queue()
        self._mic_queue: queue.Queue[Any] = queue.Queue()
        self._worker_threads: list[threading.Thread] = []

        self.speaker_recorder: Any | None = None
        self.mic_recorder: Any | None = None
        self.transcriber: Any | None = None
        self.responder: Any | None = responder

        self._prewarmed_remote_model: Any | None = None
        self._prewarmed_remote_key: tuple[Any, ...] | None = None
        self._prewarm_thread: threading.Thread | None = None
        self._prewarm_generation: int = 0
        self._shutting_down: bool = False

        self.recording: bool = False
        self.pipeline_ready: bool = False
        self.chat_streaming: bool = False
        self.active_chat_message_id: str | None = None
        self._chat_cancel_event: threading.Event | None = None
        self.auth_token: str = ""

        self.ws_hub.subscribe(self.event_bus)
        self._unsub_transcript = self.event_bus.subscribe(TOPIC_TRANSCRIPT, self._on_transcript_event)
        self._unsub_response = self.event_bus.subscribe(TOPIC_RESPONSE, self._on_response_event)

        if self.config.transcription_mode == "remote" and self.config.remote_ssh_enabled:
            self._start_remote_prewarm()

    def _close_prewarmed_remote_model(self) -> None:
        """Close and clear any cached pre-warmed RemoteWhisperTranscriber."""
        model = self._prewarmed_remote_model
        self._prewarmed_remote_model = None
        self._prewarmed_remote_key = None
        if model is not None and hasattr(model, "close"):
            try:
                model.close()
            except Exception:
                pass

    def _start_remote_prewarm(self) -> None:
        """Launch a daemon thread to pre-warm RemoteWhisperTranscriber without blocking startup."""
        with self._lock:
            if self._shutting_down:
                return
            if self.config.transcription_mode != "remote" or not self.config.remote_ssh_enabled:
                return
            key = _remote_model_key(self.config)
            if (
                self._prewarmed_remote_model is not None
                and self._prewarmed_remote_key == key
                and not getattr(self._prewarmed_remote_model, "_closed", False)
            ):
                return
            self._prewarm_generation += 1
            generation = self._prewarm_generation
            cfg_snapshot = AppConfig(**asdict(self.config))
            thread = threading.Thread(
                target=self._run_remote_prewarm,
                args=(generation, key, cfg_snapshot),
                daemon=True,
                name="prompter-remote-prewarm",
            )
            self._prewarm_thread = thread
        thread.start()

    def _run_remote_prewarm(
        self,
        generation: int,
        key: tuple[Any, ...],
        cfg: AppConfig,
    ) -> None:
        """Background worker that initializes RemoteWhisperTranscriber and caches it if still current."""
        self.log_manager.set_status("whisper", "Підготовка віддаленого Whisper...", "busy")
        self.log_manager.log_info(
            "RemoteWhisper",
            "Фоновий прогрів віддаленого Whisper та SSH-тунелю...",
        )
        try:
            model = self._transcriber_model_factory(cfg, self.log_manager)
        except Exception as exc:
            with self._lock:
                is_current = not self._shutting_down and generation == self._prewarm_generation
            if is_current:
                self.log_manager.set_status("whisper", "Помилка прогріву Whisper", "error")
                self.log_manager.log_warn(
                    "RemoteWhisper",
                    f"Фоновий прогрів віддаленого Whisper не вдався: {exc}",
                )
            return

        stale = False
        with self._lock:
            if self._shutting_down or generation != self._prewarm_generation:
                stale = True
            else:
                if self._prewarmed_remote_model is not None and self._prewarmed_remote_model is not model:
                    self._close_prewarmed_remote_model()
                self._prewarmed_remote_model = model
                self._prewarmed_remote_key = key

        if stale and model is not None and hasattr(model, "close"):
            try:
                model.close()
            except Exception:
                pass

    def _get_active_gemini_model(self) -> str:
        active = (self.config.active_responder_model or "").strip()
        if active:
            return active
        if self.config.gemini_responder_models:
            return self.config.gemini_responder_models[0]
        return DEFAULT_RESPONDER_MODELS[0]

    def _build_ordered_models(self, preferred: str | None = None) -> tuple[str, ...]:
        ordered: list[str] = []
        if preferred and preferred.strip():
            ordered.append(preferred.strip())
        for model in list(self.config.gemini_responder_models) + list(DEFAULT_RESPONDER_MODELS):
            if model and model not in ordered:
                ordered.append(model)
        return tuple(ordered)

    def _default_responder_factory(
        self,
        cfg: AppConfig,
        lm: LogManager,
        bus: EventBus,
    ) -> ResponderProvider:
        return create_responder(
            provider=cfg.responder_provider,
            config=cfg,
            log_manager=lm,
            event_bus=bus,
        )

    def _ensure_responder(self) -> Any:
        with self._lock:
            if self.responder is None:
                self.responder = self._responder_factory(
                    self.config,
                    self.log_manager,
                    self.event_bus,
                )
            return self.responder

    def _on_transcript_event(self, event: AppEvent) -> None:
        entries = event.payload.get("entries")
        if not isinstance(entries, list):
            return
        for item in entries:
            if not isinstance(item, dict):
                continue
            speaker = str(item.get("speaker", ""))
            text = str(item.get("text", ""))
            if not text:
                continue
            ts_raw = item.get("timestamp")
            ts = datetime.fromisoformat(ts_raw) if isinstance(ts_raw, str) and ts_raw else None
            self.session_store.add_transcript(
                speaker=speaker,
                text=text,
                timestamp=ts,
                replace_last=(not item.get("is_new_phrase", True)),
            )

    def _on_response_event(self, event: AppEvent) -> None:
        if not event.payload.get("is_final"):
            return
        text = str(event.payload.get("text", ""))
        if not text:
            return
        self.session_store.add_response(
            text=text,
            model_name=str(event.payload.get("model_name", "")),
            ttft_seconds=float(event.payload.get("ttft_seconds", 0.0)),
            elapsed_seconds=float(event.payload.get("elapsed_seconds", 0.0)),
        )

    def get_state(self) -> StateResponse:
        """Return a complete JSON-serializable state snapshot."""
        snap = self.session_store.snapshot()
        logs = [
            {
                "seq": entry.seq,
                "level": entry.level,
                "source": entry.source,
                "message": entry.message,
                "timestamp": entry.timestamp,
                "formatted": entry.formatted,
            }
            for entry in self.log_manager.get_entries_since(0)[0]
        ]
        with self._lock:
            recording = self.recording
            pipeline_ready = self.pipeline_ready
            chat_streaming = self.chat_streaming
            active_chat_id = self.active_chat_message_id

        return StateResponse(
            session_id=snap.session_id,
            recording=recording,
            pipeline_ready=pipeline_ready,
            chat_streaming=chat_streaming,
            active_chat_message_id=active_chat_id,
            config=mask_config_dict(self.config.to_dict()),
            available_gemini_models=list(AVAILABLE_GEMINI_MODELS),
            available_gemini_transcriber_models=list(AVAILABLE_GEMINI_TRANSCRIBER_MODELS),
            available_claude_models=list(AVAILABLE_CLAUDE_MODELS),
            statuses=self.log_manager.get_statuses(),
            transcripts=[t.to_dict() for t in snap.transcripts],
            responses=[r.to_dict() for r in snap.responses],
            chat_messages=[m.to_dict() for m in snap.chat_messages],
            context_files=[ContextFileMeta(**item) for item in self.context_files.list_meta()],
            logs=logs,
            audio_devices=self._device_lister(),
        )

    def update_config(self, update: ConfigUpdateRequest) -> dict[str, Any]:
        """Apply partial configuration updates, persist, and sync live components."""
        payload = update.model_dump(exclude_unset=True)
        with self._lock:
            for secret_key in SECRET_CONFIG_KEYS:
                if secret_key not in payload:
                    continue
                current = getattr(self.config, secret_key, "") or ""
                supplied = payload[secret_key]
                if current and supplied is not None and str(supplied) == mask_secret(current):
                    del payload[secret_key]
                elif supplied is None or not str(supplied).strip():
                    payload[secret_key] = ""
            prev_active_profile_id = self.config.active_prompt_profile_id
            prev_responder_provider = self.config.responder_provider
            prev_gemini_api_key = self.config.gemini_api_key
            prev_anthropic_api_key = self.config.anthropic_api_key
            changed_pipeline_fields = [
                key
                for key in _AUDIO_PIPELINE_RESTART_FIELDS
                if key in payload and getattr(self.config, key) != payload[key]
            ]
            for key, value in payload.items():
                if key in ("gemini_api_key", "openai_api_key", "anthropic_api_key"):
                    setattr(self.config, key, str(value or "").strip())
                elif key == "ui_theme":
                    self.config.ui_theme = normalize_ui_theme(value)
                elif key == "responder_provider":
                    self.config.responder_provider = normalize_responder_provider(value)
                elif key == "gemini_responder_models" and isinstance(value, list):
                    self.config.gemini_responder_models = normalize_model_tuple(
                        value, DEFAULT_RESPONDER_MODELS
                    )
                elif key == "claude_responder_models" and isinstance(value, list):
                    self.config.claude_responder_models = normalize_model_tuple(
                        value, DEFAULT_CLAUDE_RESPONDER_MODELS
                    )
                elif key == "widget_scales" and isinstance(value, dict):
                    merged_scales = dict(self.config.widget_scales)
                    merged_scales.update(value)
                    self.config.widget_scales = normalize_widget_scales(merged_scales)
                elif key == "layout_ratios" and isinstance(value, dict):
                    merged_ratios = dict(self.config.layout_ratios)
                    merged_ratios.update(value)
                    self.config.layout_ratios = normalize_layout_ratios(merged_ratios)
                elif key == "prompt_profiles" and isinstance(value, list):
                    self.config.prompt_profiles = normalize_prompt_profiles(value)
                elif key == "active_prompt_profile_id":
                    clean_id = str(value).strip() if value is not None else ""
                    self.config.active_prompt_profile_id = clean_id or DEFAULT_PROMPT_PROFILE_ID
                elif key == "active_responder_model":
                    clean = str(value).strip() if value is not None else ""
                    self.config.active_responder_model = clean or None
                    if clean:
                        if self.config.responder_provider == "claude" or clean in AVAILABLE_CLAUDE_MODELS:
                            ordered_claude = [clean] + [
                                m for m in self.config.claude_responder_models if m != clean
                            ]
                            self.config.claude_responder_models = tuple(ordered_claude)
                        else:
                            self.config.gemini_responder_models = self._build_ordered_models(clean)
                elif key == "max_chat_history" and value is not None:
                    self.config.max_chat_history = max(2, int(value))
                elif key == "phrase_overlap_ratio" and value is not None:
                    self.config.phrase_overlap_ratio = clamp_phrase_overlap_ratio(value)
                else:
                    setattr(self.config, key, value)

            self.config.prompt_profiles = normalize_prompt_profiles(self.config.prompt_profiles)
            active_profile = self.config.get_prompt_profile(self.config.active_prompt_profile_id)
            if active_profile is None:
                self.config.active_prompt_profile_id = DEFAULT_PROMPT_PROFILE_ID
                active_profile = self.config.get_prompt_profile(DEFAULT_PROMPT_PROFILE_ID)

            active_profile_changed = self.config.active_prompt_profile_id != prev_active_profile_id
            sync_interview_prompt = "interview_system_prompt" in payload
            sync_chat_prompt = "chat_system_prompt" in payload
            if active_profile is not None and (active_profile_changed or "prompt_profiles" in payload):
                if "interview_system_prompt" not in payload:
                    self.config.interview_system_prompt = active_profile["interview_system_prompt"]
                    sync_interview_prompt = True
                if "chat_system_prompt" not in payload:
                    self.config.chat_system_prompt = active_profile["chat_system_prompt"]
                    sync_chat_prompt = True

            self.config.save(self.config_path)

            if self.transcriber is not None and "phrase_overlap_ratio" in payload:
                self.transcriber.phrase_overlap_ratio = self.config.phrase_overlap_ratio

            responder_reset_needed = (
                self.config.responder_provider != prev_responder_provider
                or self.config.gemini_api_key != prev_gemini_api_key
                or self.config.anthropic_api_key != prev_anthropic_api_key
            )
            if responder_reset_needed and self.responder is not None:
                self.responder = None
                try:
                    self.responder = self._responder_factory(
                        self.config,
                        self.log_manager,
                        self.event_bus,
                    )
                except Exception as exc:
                    self.log_manager.log_warn(
                        "Налаштування",
                        f"Не вдалося перестворити AI-відповідача ({self.config.responder_provider}): {exc}",
                    )
            elif self.responder is not None:
                if "active_responder_model" in payload and self.config.active_responder_model:
                    if hasattr(self.responder, "set_active_model"):
                        self.responder.set_active_model(self.config.active_responder_model)
                    else:
                        self.responder.models = self.config.gemini_responder_models
                if "auto_respond" in payload and hasattr(self.responder, "set_auto_respond"):
                    self.responder.set_auto_respond(self.config.auto_respond)
                if "response_interval" in payload and hasattr(self.responder, "update_response_interval"):
                    self.responder.update_response_interval(self.config.response_interval)
                if sync_interview_prompt:
                    self.responder.system_prompt = self.config.interview_system_prompt
                if sync_chat_prompt:
                    self.responder.chat_system_prompt = self.config.chat_system_prompt

            self.log_manager.log_info("Налаштування", "Конфігурацію оновлено.")

            current_remote_key = _remote_model_key(self.config)
            remote_prewarm_wanted = (
                self.config.transcription_mode == "remote" and self.config.remote_ssh_enabled
            )
            if self._prewarmed_remote_key != current_remote_key or not remote_prewarm_wanted:
                self._prewarm_generation += 1
                if self.recording:
                    self._prewarmed_remote_model = None
                    self._prewarmed_remote_key = None
                else:
                    self._close_prewarmed_remote_model()
            if not self.recording and remote_prewarm_wanted:
                self._start_remote_prewarm()

            if self.recording and changed_pipeline_fields:
                fields_str = ", ".join(changed_pipeline_fields)
                self.log_manager.log_warn(
                    "Налаштування",
                    f"Змінено параметри аудіо-пайплайну ({fields_str}) під час активного запису. "
                    "Перезапустіть запис для застосування змін.",
                )
                self.log_manager.set_status("audio", "Потрібен перезапуск запису", "warn")
            return mask_config_dict(self.config.to_dict())

    def _cleanup_recording_resources(
        self,
        speaker_recorder: Any | None = None,
        mic_recorder: Any | None = None,
    ) -> None:
        """Stop active recorders, drain queues, and reset recording flags."""
        self._stop_event.set()
        spk = self.speaker_recorder if self.speaker_recorder is not None else speaker_recorder
        mic = self.mic_recorder if self.mic_recorder is not None else mic_recorder
        if spk is not None:
            try:
                spk.stop()
            except Exception:
                pass
            finally:
                self.speaker_recorder = None
        if mic is not None:
            try:
                mic.stop()
            except Exception:
                pass
            finally:
                self.mic_recorder = None
        _drain_queue(self._speaker_queue)
        _drain_queue(self._mic_queue)
        self.recording = False
        self.pipeline_ready = False

    def _close_previous_transcriber(self) -> None:
        """Close previous transcriber or its audio_model cleanly if it defines close()."""
        transcriber = self.transcriber
        if transcriber is None:
            return
        for target in (transcriber, getattr(transcriber, "audio_model", None)):
            if target is None or target is self._prewarmed_remote_model:
                continue
            if hasattr(target, "close"):
                try:
                    target.close()
                except Exception:
                    pass

    def start_recording(self) -> RecordingActionResponse:
        """Start audio capture, transcription, and auto-responder threads."""
        with self._lock:
            if self.recording:
                return RecordingActionResponse(
                    ok=True,
                    recording=True,
                    pipeline_ready=self.pipeline_ready,
                    message="Запис уже активний.",
                )

            self._stop_event = threading.Event()
            _drain_queue(self._speaker_queue)
            _drain_queue(self._mic_queue)

            speaker_recorder = None
            mic_recorder = None
            model = None
            try:
                self._close_previous_transcriber()
                speaker_recorder = self._speaker_recorder_factory(self.config, self.log_manager)
                speaker_recorder.record_into_queue(self._speaker_queue)
                self.speaker_recorder = speaker_recorder

                mic_source = None
                if self.config.mic_enabled:
                    mic_recorder = self._mic_recorder_factory(self.config, self.log_manager)
                    mic_recorder.record_into_queue(self._mic_queue)
                    self.mic_recorder = mic_recorder
                    mic_source = getattr(mic_recorder, "source", None)

                current_remote_key = _remote_model_key(self.config)
                if (
                    self.config.transcription_mode == "remote"
                    and self._prewarmed_remote_model is not None
                    and self._prewarmed_remote_key == current_remote_key
                    and not getattr(self._prewarmed_remote_model, "_closed", False)
                ):
                    model = self._prewarmed_remote_model
                else:
                    model = self._transcriber_model_factory(self.config, self.log_manager)
                transcriber = self._transcriber_factory(
                    mic_source=mic_source,
                    speaker_source=getattr(speaker_recorder, "source", None),
                    model=model,
                    config=self.config,
                    log_manager=self.log_manager,
                    event_bus=self.event_bus,
                )
                self.transcriber = transcriber

                responder = self._ensure_responder()
                if hasattr(responder, "set_auto_respond"):
                    responder.set_auto_respond(self.config.auto_respond)

                stop_ev = self._stop_event
                transcribe_thread = threading.Thread(
                    target=transcriber.transcribe_audio_queue,
                    args=(self._speaker_queue,),
                    kwargs={"mic_queue": self._mic_queue, "stop_event": stop_ev},
                    daemon=True,
                    name="prompter-transcriber",
                )
                respond_thread = threading.Thread(
                    target=responder.respond_to_transcriber,
                    args=(transcriber,),
                    kwargs={"stop_event": stop_ev},
                    daemon=True,
                    name="prompter-responder",
                )
                self._worker_threads = [transcribe_thread, respond_thread]
                transcribe_thread.start()
                respond_thread.start()
            except Exception as exc:
                threads = list(self._worker_threads)
                self._worker_threads.clear()
                self._cleanup_recording_resources(
                    speaker_recorder=speaker_recorder,
                    mic_recorder=mic_recorder,
                )
                if model is not None and model is not self._prewarmed_remote_model and hasattr(model, "close"):
                    try:
                        model.close()
                    except Exception:
                        pass
                self._close_previous_transcriber()
                self.transcriber = None
                for thread in threads:
                    if thread.is_alive():
                        thread.join(timeout=1.0)
                self.log_manager.set_status("audio", "Помилка запуску", "error")
                self.log_manager.log_error("Система", f"Не вдалося запустити запис: {exc}")
                raise

            self.recording = True
            self.pipeline_ready = True
            self.log_manager.set_status("audio", "Запис активний", "ok")
            self.log_manager.log_info("Система", "Пайплайн запису та транскрибації запущено.")
            return RecordingActionResponse(
                ok=True,
                recording=True,
                pipeline_ready=True,
                message="Запис запущено.",
            )

    def stop_recording(self) -> RecordingActionResponse:
        """Stop active audio recorders and background transcription/response loops."""
        with self._lock:
            threads = list(self._worker_threads)
            self._worker_threads.clear()
            self._cleanup_recording_resources()
            self.log_manager.set_status("audio", "Зупинено", "idle")
            self.log_manager.log_info("Система", "Пайплайн запису зупинено.")

        for thread in threads:
            if thread.is_alive():
                thread.join(timeout=2.0)

        with self._lock:
            self._close_previous_transcriber()

        return RecordingActionResponse(
            ok=True,
            recording=False,
            pipeline_ready=False,
            message="Запис зупинено.",
        )

    def _build_transcript_context(self, include_override: bool | None) -> str | None:
        use_context = (
            self.config.include_transcript_context
            if include_override is None
            else bool(include_override)
        )
        if not use_context:
            return None
        if self.transcriber is not None and hasattr(self.transcriber, "get_transcript"):
            text = str(self.transcriber.get_transcript() or "").strip()
            if text:
                return text
        snap = self.session_store.snapshot()
        if not snap.transcripts:
            return None
        lines = [f"[{t.speaker}]: {t.text}" for t in snap.transcripts[-self.config.max_context_phrases :]]
        return "\n".join(lines).strip() or None

    def send_chat_message(
        self,
        message: str,
        include_transcript_context: bool | None = None,
        regenerate_user_message_id: str | None = None,
    ) -> ChatSendResponse:
        """Validate, record, and stream a multi-turn chat response in the background.

        With regenerate_user_message_id the existing user turn is reused (not appended again) and the
        history sent to the model ends right before that turn.
        """
        clean_text = (message or "").strip()
        if not clean_text:
            raise HTTPException(status_code=400, detail="Повідомлення чату не може бути порожнім.")

        with self._lock:
            if self._chat_stream_active():
                raise HTTPException(status_code=409, detail="Генерація відповіді вже триває.")
            responder = self._ensure_responder()

            snap = self.session_store.snapshot()
            max_hist = max(2, int(self.config.max_chat_history))
            prior_messages = list(snap.chat_messages)
            if regenerate_user_message_id:
                for idx, m in enumerate(prior_messages):
                    if m.message_id == regenerate_user_message_id:
                        prior_messages = prior_messages[:idx]
                        break
            history_snapshot = [
                {"role": m.role, "text": m.text}
                for m in prior_messages[-max_hist:]
                if m.role in ("user", "assistant") and m.text
            ]
            transcript_context = self._build_transcript_context(include_transcript_context)
            enabled_context_files = self.context_files.get_enabled_files()

            assistant_msg_id = uuid.uuid4().hex[:12]
            if regenerate_user_message_id:
                user_msg_id = regenerate_user_message_id
            else:
                user_msg_id = uuid.uuid4().hex[:12]
                self.session_store.add_chat_message(
                    role="user",
                    text=clean_text,
                    message_id=user_msg_id,
                )
                emit_chat_message(
                    self.event_bus,
                    role="user",
                    text=clean_text,
                    message_id=user_msg_id,
                )

            cancel_event = threading.Event()
            self._chat_cancel_event = cancel_event
            self.chat_streaming = True
            self.active_chat_message_id = assistant_msg_id

        threading.Thread(
            target=self._run_chat_stream,
            args=(
                responder,
                clean_text,
                history_snapshot,
                transcript_context,
                enabled_context_files,
                cancel_event,
                assistant_msg_id,
            ),
            daemon=True,
        ).start()

        return ChatSendResponse(
            ok=True,
            user_message_id=user_msg_id,
            assistant_message_id=assistant_msg_id,
        )

    def _run_chat_stream(
        self,
        responder: Any,
        message: str,
        history: list[dict[str, str]],
        transcript_context: str | None,
        context_files: list[ContextFile],
        cancel_event: threading.Event,
        assistant_msg_id: str,
    ) -> None:
        t0 = time.time()
        try:
            stream_kwargs: dict[str, Any] = {
                "message": message,
                "history": history,
                "transcript_context": transcript_context,
                "cancel_event": cancel_event,
                "system_prompt": self.config.chat_system_prompt,
            }
            if context_files or self._accepts_kwarg(responder.send_chat_message_stream, "context_files"):
                stream_kwargs["context_files"] = context_files
            for chunk in responder.send_chat_message_stream(**stream_kwargs):
                if chunk.is_final:
                    elapsed = time.time() - t0
                    self.session_store.add_chat_message(
                        role="assistant",
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        elapsed_seconds=elapsed,
                        cancelled=chunk.cancelled,
                        message_id=assistant_msg_id,
                    )
                    emit_chat_chunk(
                        self.event_bus,
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        is_final=True,
                        cancelled=chunk.cancelled,
                        message_id=assistant_msg_id,
                        elapsed_seconds=elapsed,
                    )
                else:
                    emit_chat_chunk(
                        self.event_bus,
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        is_final=False,
                        cancelled=False,
                        message_id=assistant_msg_id,
                    )
        except Exception as exc:
            self.log_manager.log_error("Чат", f"Помилка генерації відповіді: {exc}")
            emit_chat_error(self.event_bus, str(exc), message_id=assistant_msg_id)
        finally:
            with self._lock:
                # A newer stream may already own this state; only the owner clears it.
                if self.active_chat_message_id == assistant_msg_id:
                    self.chat_streaming = False
                    self.active_chat_message_id = None
                    self._chat_cancel_event = None

    def _chat_stream_active(self) -> bool:
        """True while a chat stream runs and was not asked to cancel (call under self._lock)."""
        if not self.chat_streaming:
            return False
        cancel_event = self._chat_cancel_event
        return cancel_event is None or not cancel_event.is_set()

    def cancel_chat_generation(self) -> ChatActionResponse:
        """Signal cooperative cancellation; the stream thread clears chat_streaming when it exits."""
        with self._lock:
            was_streaming = self._chat_stream_active()
            if self._chat_cancel_event is not None:
                self._chat_cancel_event.set()
        return ChatActionResponse(
            ok=True,
            message="Генерацію скасовано." if was_streaming else "Активної генерації немає.",
        )

    def regenerate_chat_response(self, message_id: str | None = None) -> ChatSendResponse:
        """Re-run the user prompt corresponding to message_id or the latest user turn."""
        with self._lock:
            if self.chat_streaming:
                raise HTTPException(status_code=409, detail="Генерація відповіді вже триває.")

        messages = self.session_store.snapshot().chat_messages
        target = None
        if message_id:
            for idx, msg in enumerate(messages):
                if msg.message_id == message_id:
                    if msg.role == "user" and msg.text.strip():
                        target = msg
                    else:
                        for prev in reversed(messages[:idx]):
                            if prev.role == "user" and prev.text.strip():
                                target = prev
                                break
                    break
        if target is None:
            for msg in reversed(messages):
                if msg.role == "user" and msg.text.strip():
                    target = msg
                    break
        if target is None:
            raise HTTPException(status_code=400, detail="Немає попереднього запиту користувача для повторної генерації.")
        return self.send_chat_message(target.text, regenerate_user_message_id=target.message_id)

    def clear_chat(self) -> ChatActionResponse:
        """Clear chat history while preserving session transcripts."""
        with self._lock:
            if self.chat_streaming:
                raise HTTPException(status_code=409, detail="Спочатку зупиніть поточну генерацію.")
        self.session_store.clear_chat()
        emit_chat_cleared(self.event_bus)
        return ChatActionResponse(ok=True, message="Історію чату очищено.")

    @staticmethod
    def _accepts_kwarg(fn: Any, kwarg_name: str) -> bool:
        try:
            params = inspect.signature(fn).parameters
        except (TypeError, ValueError):
            return False
        if kwarg_name in params:
            return True
        return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())

    def _emit_context_files_updated(self) -> list[ContextFileMeta]:
        files_meta = self.context_files.list_meta()
        self.event_bus.publish(
            TOPIC_SESSION,
            {
                "type": "context_files_updated",
                "files": files_meta,
                "context_files": files_meta,
            },
        )
        return [ContextFileMeta(**item) for item in files_meta]

    def list_context_files(self) -> ContextFilesResponse:
        """Return metadata for all attached chat context files."""
        return ContextFilesResponse(
            ok=True,
            files=[ContextFileMeta(**item) for item in self.context_files.list_meta()],
        )

    def upload_context_files(
        self,
        uploaded: list[tuple[str, bytes, str | None]],
    ) -> ContextFilesResponse:
        """Validate and store uploaded context files, emitting a session update."""
        if not uploaded:
            raise HTTPException(status_code=400, detail="Не передано жодного файлу для завантаження.")
        for filename, data, content_type in uploaded:
            try:
                self.context_files.add_file(filename=filename, data=data, content_type=content_type)
            except ContextFileError as exc:
                raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
        files = self._emit_context_files_updated()
        return ContextFilesResponse(ok=True, files=files)

    def toggle_context_file(self, file_id: str, enabled: bool) -> ContextFileToggleResponse:
        """Enable or mute an attached context file by ID."""
        updated = self.context_files.set_enabled(file_id=file_id, enabled=enabled)
        if updated is None:
            raise HTTPException(status_code=404, detail="Контекстний файл не знайдено.")
        self._emit_context_files_updated()
        return ContextFileToggleResponse(ok=True, file=ContextFileMeta(**updated.to_meta_dict()))

    def delete_context_file(self, file_id: str) -> ContextFilesResponse:
        """Remove a single attached context file by ID."""
        if not self.context_files.remove_file(file_id=file_id):
            raise HTTPException(status_code=404, detail="Контекстний файл не знайдено.")
        files = self._emit_context_files_updated()
        return ContextFilesResponse(ok=True, files=files)

    def clear_context_files(self) -> ContextFilesResponse:
        """Remove all attached context files."""
        self.context_files.clear()
        files = self._emit_context_files_updated()
        return ContextFilesResponse(ok=True, files=files)

    def clear_transcript(self) -> ChatActionResponse:
        """Clear session transcripts and rolling transcriber state while preserving chat history."""
        with self._lock:
            if self.transcriber is not None and hasattr(self.transcriber, "clear_transcript_data"):
                self.transcriber.clear_transcript_data()
        self.session_store.clear_transcripts()
        return ChatActionResponse(ok=True, message="Транскрипт очищено.")

    def clear_session(self) -> SessionClearResponse:
        """Reset the active session (transcripts, responses, chat, context files)."""
        with self._lock:
            if self.chat_streaming:
                raise HTTPException(status_code=409, detail="Спочатку зупиніть поточну генерацію.")
            if self.transcriber is not None and hasattr(self.transcriber, "clear_transcript_data"):
                self.transcriber.clear_transcript_data()
        had_files = self.context_files.clear() > 0
        self.session_store.clear()
        if had_files:
            self._emit_context_files_updated()
        return SessionClearResponse(ok=True, session_id=self.session_store.session_id)

    def export_session_response(self, fmt: str) -> Response:
        """Render the active session in Markdown, JSON, or plain text."""
        normalized = (fmt or "md").strip().lower()
        snap = self.session_store.snapshot()
        if normalized in ("md", "markdown"):
            body = export_markdown(snap)
            media_type = "text/markdown; charset=utf-8"
            ext = "md"
        elif normalized == "json":
            body = export_json(snap)
            media_type = "application/json; charset=utf-8"
            ext = "json"
        elif normalized in ("txt", "text"):
            body = export_text(snap)
            media_type = "text/plain; charset=utf-8"
            ext = "txt"
        else:
            raise HTTPException(status_code=400, detail=f"Непідтримуваний формат експорту: {fmt}")

        return Response(
            content=body,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="session_{snap.session_id}.{ext}"',
            },
        )

    def test_remote_transcriber(
        self,
        request: RemoteWhisperTestRequest | None = None,
    ) -> RemoteWhisperTestResponse:
        """Probe GET /health on the configured (or overridden) remote Whisper server."""
        with self._lock:
            cfg = self.config
            url = (
                request.remote_whisper_url
                if request is not None and request.remote_whisper_url is not None
                else cfg.remote_whisper_url
            )
            api_key = (
                request.remote_whisper_api_key
                if request is not None and request.remote_whisper_api_key is not None
                else cfg.remote_whisper_api_key
            )
            ssh_enabled = (
                request.remote_ssh_enabled
                if request is not None and request.remote_ssh_enabled is not None
                else cfg.remote_ssh_enabled
            )
            ssh_host = (
                request.remote_ssh_host
                if request is not None and request.remote_ssh_host is not None
                else cfg.remote_ssh_host
            )
            ssh_port = (
                request.remote_ssh_port
                if request is not None and request.remote_ssh_port is not None
                else cfg.remote_ssh_port
            )
            ssh_local_port = (
                request.remote_ssh_local_port
                if request is not None and request.remote_ssh_local_port is not None
                else cfg.remote_ssh_local_port
            )
            ssh_remote_port = (
                request.remote_ssh_remote_port
                if request is not None and request.remote_ssh_remote_port is not None
                else cfg.remote_ssh_remote_port
            )
            ssh_start_command = (
                request.remote_ssh_start_command
                if request is not None and request.remote_ssh_start_command is not None
                else cfg.remote_ssh_start_command
            )
            ssh_dir = (
                request.remote_ssh_dir
                if request is not None and request.remote_ssh_dir is not None
                else cfg.remote_ssh_dir
            )
            active_model = getattr(self.transcriber, "audio_model", None) if self.recording else None
            prewarmed_model = self._prewarmed_remote_model

        for candidate in (active_model, prewarmed_model):
            if _remote_connection_matches(
                candidate,
                base_url=url,
                api_key=api_key,
                ssh_enabled=ssh_enabled,
                ssh_host=ssh_host,
                ssh_port=ssh_port,
                ssh_local_port=ssh_local_port,
                ssh_remote_port=ssh_remote_port,
                ssh_start_command=ssh_start_command,
                ssh_dir=ssh_dir,
            ):
                return RemoteWhisperTestResponse(**candidate.probe_health())

        if ssh_enabled:
            temp_provider: RemoteWhisperTranscriber | None = None
            try:
                temp_provider = RemoteWhisperTranscriber(
                    base_url=url,
                    model=cfg.remote_whisper_model,
                    api_key=api_key,
                    ssh_enabled=True,
                    ssh_host=ssh_host,
                    ssh_port=ssh_port,
                    ssh_local_port=ssh_local_port,
                    ssh_remote_port=ssh_remote_port,
                    ssh_start_command=ssh_start_command,
                    ssh_dir=ssh_dir,
                    log_manager=self.log_manager,
                )
                return RemoteWhisperTestResponse(**temp_provider.probe_health())
            except Exception as exc:
                return RemoteWhisperTestResponse(ok=False, error=str(exc))
            finally:
                if temp_provider is not None:
                    temp_provider.close()

        return RemoteWhisperTestResponse(**probe_remote_whisper_health(url, api_key=api_key))

    def shutdown(self) -> None:
        """Release resources cleanly on server shutdown."""
        with self._lock:
            self._shutting_down = True
            self._prewarm_generation += 1
        self.cancel_chat_generation()
        if self.recording:
            self.stop_recording()
        with self._lock:
            self._close_previous_transcriber()
            self._close_prewarmed_remote_model()
        self.ws_hub.unsubscribe()
        self._unsub_transcript()
        self._unsub_response()


def create_app(
    runtime: ServerRuntime | None = None,
    frontend_dist_dir: str | Path | None = None,
    auth_token: str | None = None,
    allowed_hosts: Sequence[str] | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    active_runtime = runtime or ServerRuntime()
    token = auth_token or secrets.token_urlsafe(32)
    active_runtime.auth_token = token
    dist_path = (
        Path(frontend_dist_dir)
        if frontend_dist_dir is not None
        else resolve_frontend_dist_dir()
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        active_runtime.ws_hub.attach_loop(asyncio.get_running_loop())
        try:
            yield
        finally:
            active_runtime.shutdown()

    app = FastAPI(
        title="Prompter Backend API",
        version="1.0.0",
        description="REST and WebSocket bridge for Prompter real-time transcription and Gemini AI chat.",
        lifespan=lifespan,
    )
    app.state.runtime = active_runtime
    app.state.auth_token = token

    @app.middleware("http")
    async def require_token(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method != "OPTIONS":
            if not _token_matches(token, request.headers.get(AUTH_HEADER)):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing or invalid X-Prompter-Token header."},
                )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts or ALLOWED_HOSTS))

    @app.get("/api/health", response_model=HealthResponse)
    def get_health() -> HealthResponse:
        with active_runtime._lock:
            return HealthResponse(
                status="ok",
                version="1.0.0",
                recording=active_runtime.recording,
                pipeline_ready=active_runtime.pipeline_ready,
                chat_streaming=active_runtime.chat_streaming,
            )

    @app.get("/api/state", response_model=StateResponse)
    def get_state() -> StateResponse:
        return active_runtime.get_state()

    @app.put("/api/config", response_model=ConfigUpdateResponse)
    def put_config(body: ConfigUpdateRequest) -> ConfigUpdateResponse:
        updated = active_runtime.update_config(body)
        return ConfigUpdateResponse(ok=True, config=updated)

    @app.post("/api/recording/start", response_model=RecordingActionResponse)
    def post_recording_start() -> RecordingActionResponse:
        return active_runtime.start_recording()

    @app.post("/api/recording/stop", response_model=RecordingActionResponse)
    def post_recording_stop() -> RecordingActionResponse:
        return active_runtime.stop_recording()

    @app.post("/api/transcriber/test-remote", response_model=RemoteWhisperTestResponse)
    def post_transcriber_test_remote(
        body: RemoteWhisperTestRequest | None = None,
    ) -> RemoteWhisperTestResponse:
        return active_runtime.test_remote_transcriber(body)

    @app.post("/api/chat/send", response_model=ChatSendResponse)
    def post_chat_send(body: ChatSendRequest) -> ChatSendResponse:
        return active_runtime.send_chat_message(
            message=body.message,
            include_transcript_context=body.include_transcript_context,
        )

    @app.post("/api/chat/cancel", response_model=ChatActionResponse)
    def post_chat_cancel() -> ChatActionResponse:
        return active_runtime.cancel_chat_generation()

    @app.post("/api/chat/regenerate", response_model=ChatSendResponse)
    def post_chat_regenerate(body: ChatRegenerateRequest | None = None) -> ChatSendResponse:
        target_id = body.message_id if body is not None else None
        return active_runtime.regenerate_chat_response(message_id=target_id)

    @app.post("/api/chat/clear", response_model=ChatActionResponse)
    def post_chat_clear() -> ChatActionResponse:
        return active_runtime.clear_chat()

    @app.post("/api/context/files", response_model=ContextFilesResponse)
    async def post_context_files(request: Request) -> ContextFilesResponse:
        uploaded = await _parse_multipart_files(request, field_name="files")
        return active_runtime.upload_context_files(uploaded)

    @app.get("/api/context/files", response_model=ContextFilesResponse)
    def get_context_files() -> ContextFilesResponse:
        return active_runtime.list_context_files()

    @app.patch("/api/context/files/{file_id}", response_model=ContextFileToggleResponse)
    def patch_context_file(file_id: str, body: ContextFileToggleRequest) -> ContextFileToggleResponse:
        return active_runtime.toggle_context_file(file_id=file_id, enabled=body.enabled)

    @app.delete("/api/context/files/{file_id}", response_model=ContextFilesResponse)
    def delete_context_file(file_id: str) -> ContextFilesResponse:
        return active_runtime.delete_context_file(file_id=file_id)

    @app.delete("/api/context/files", response_model=ContextFilesResponse)
    def delete_all_context_files() -> ContextFilesResponse:
        return active_runtime.clear_context_files()

    @app.post("/api/transcript/clear", response_model=ChatActionResponse)
    def post_transcript_clear() -> ChatActionResponse:
        return active_runtime.clear_transcript()

    @app.post("/api/session/clear", response_model=SessionClearResponse)
    def post_session_clear() -> SessionClearResponse:
        return active_runtime.clear_session()

    @app.get("/api/session/export")
    def get_session_export(
        format: str = Query(default="md", description="Export format: md, json, or txt"),
    ) -> Response:
        return active_runtime.export_session_response(format)

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        origin = websocket.headers.get("origin")
        if not _token_matches(token, websocket.query_params.get("token")) or (
            origin is not None and not _LOCAL_ORIGIN_RE.match(origin)
        ):
            await websocket.accept()
            await websocket.close(code=WS_CLOSE_UNAUTHORIZED)
            return
        await active_runtime.ws_hub.handle_connection(websocket)

    if dist_path.is_dir():
        app.mount("/", StaticFiles(directory=str(dist_path), html=True), name="frontend")

    return app
