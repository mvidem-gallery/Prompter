"""Pydantic schemas for the FastAPI REST and WebSocket bridge."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: str = "ok"
    version: str = "1.0.0"
    recording: bool = False
    pipeline_ready: bool = False
    chat_streaming: bool = False


class AudioDeviceSchema(BaseModel):
    """Normalized host audio device metadata."""

    index: int
    name: str
    sample_rate: int
    channels: int
    is_loopback: bool = False
    is_input: bool = False
    is_output: bool = False


class AudioDevicesResponse(BaseModel):
    """Available input and loopback audio devices."""

    inputs: list[AudioDeviceSchema] = Field(default_factory=list)
    loopbacks: list[AudioDeviceSchema] = Field(default_factory=list)


class PromptProfileSchema(BaseModel):
    """Prompt profile definition for interview and chat system prompts."""

    id: str
    name: str
    description: str = ""
    interview_system_prompt: str
    chat_system_prompt: str
    is_builtin: bool = False


class ConfigUpdateRequest(BaseModel):
    """Partial configuration update payload for PUT /api/config."""

    transcription_mode: str | None = None
    transcription_language: str | None = None
    whisper_model_size: str | None = None
    whisper_initial_prompt: str | None = None
    remote_whisper_url: str | None = None
    remote_whisper_model: str | None = None
    remote_whisper_api_key: str | None = None
    remote_ssh_enabled: bool | None = None
    remote_ssh_host: str | None = None
    remote_ssh_port: int | None = None
    remote_ssh_local_port: int | None = None
    remote_ssh_remote_port: int | None = None
    remote_ssh_start_command: str | None = None
    remote_ssh_dir: str | None = None
    gemini_transcriber_model: str | None = None
    gemini_transcriber_prompt: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    responder_provider: str | None = None
    gemini_responder_models: list[str] | None = None
    claude_responder_models: list[str] | None = None
    active_responder_model: str | None = None
    active_prompt_profile_id: str | None = None
    prompt_profiles: list[PromptProfileSchema] | None = None
    interview_system_prompt: str | None = None
    chat_system_prompt: str | None = None
    include_transcript_context: bool | None = None
    max_chat_history: int | None = None
    widget_scales: dict[str, float] | None = None
    layout_ratios: dict[str, float] | None = None
    response_interval: float | None = None
    auto_respond: bool | None = None
    max_context_phrases: int | None = None
    max_phrases: int | None = None
    phrase_timeout: float | None = None
    max_phrase_seconds: int | None = None
    phrase_overlap_ratio: float | None = None
    record_timeout: float | None = None
    energy_threshold: int | None = None
    dynamic_energy_threshold: bool | None = None
    pause_threshold: float | None = None
    non_speaking_duration: float | None = None
    mic_enabled: bool | None = None
    mic_device_index: int | None = None
    speaker_device_index: int | None = None
    sessions_dir: str | None = None
    ui_theme: str | None = None


class ConfigUpdateResponse(BaseModel):
    """Response returned by PUT /api/config."""

    ok: bool = True
    config: dict[str, Any]


class RemoteWhisperTestRequest(BaseModel):
    """Optional override payload for POST /api/transcriber/test-remote."""

    remote_whisper_url: str | None = None
    remote_whisper_api_key: str | None = None
    remote_ssh_enabled: bool | None = None
    remote_ssh_host: str | None = None
    remote_ssh_port: int | None = None
    remote_ssh_local_port: int | None = None
    remote_ssh_remote_port: int | None = None
    remote_ssh_start_command: str | None = None
    remote_ssh_dir: str | None = None


class RemoteWhisperTestResponse(BaseModel):
    """Diagnostics returned by POST /api/transcriber/test-remote."""

    ok: bool
    latency_ms: float | None = None
    model: str | None = None
    device: str | None = None
    gpu_name: str | None = None
    model_dir: str | None = None
    error: str | None = None


class ContextFileMeta(BaseModel):
    """Metadata for an uploaded chat context file."""

    id: str
    name: str
    mime_type: str
    size_bytes: int
    enabled: bool = True


class ContextFilesResponse(BaseModel):
    """Response for GET / POST / DELETE /api/context/files."""

    ok: bool = True
    files: list[ContextFileMeta] = Field(default_factory=list)


class ContextFileToggleRequest(BaseModel):
    """Payload for PATCH /api/context/files/{file_id}."""

    enabled: bool


class ContextFileToggleResponse(BaseModel):
    """Response for PATCH /api/context/files/{file_id}."""

    ok: bool = True
    file: ContextFileMeta


class StateResponse(BaseModel):
    """Full backend state snapshot returned by GET /api/state."""

    session_id: str
    recording: bool
    pipeline_ready: bool
    chat_streaming: bool
    active_chat_message_id: str | None = None
    config: dict[str, Any]
    available_gemini_models: list[str]
    available_gemini_transcriber_models: list[str]
    available_claude_models: list[str] = Field(default_factory=list)
    statuses: dict[str, dict[str, str]]
    transcripts: list[dict[str, Any]]
    responses: list[dict[str, Any]]
    chat_messages: list[dict[str, Any]]
    context_files: list[ContextFileMeta] = Field(default_factory=list)
    logs: list[dict[str, Any]]
    audio_devices: AudioDevicesResponse


class RecordingActionResponse(BaseModel):
    """Response for recording start/stop endpoints."""

    ok: bool = True
    recording: bool
    pipeline_ready: bool
    message: str = ""


class ChatSendRequest(BaseModel):
    """Payload for POST /api/chat/send."""

    message: str
    include_transcript_context: bool | None = None


class ChatSendResponse(BaseModel):
    """Response for POST /api/chat/send."""

    ok: bool = True
    user_message_id: str
    assistant_message_id: str


class ChatRegenerateRequest(BaseModel):
    """Optional target message ID for POST /api/chat/regenerate."""

    message_id: str | None = None


class ChatActionResponse(BaseModel):
    """Generic response for chat control endpoints (cancel, clear)."""

    ok: bool = True
    message: str = ""


class SessionClearResponse(BaseModel):
    """Response for POST /api/session/clear."""

    ok: bool = True
    session_id: str


class WsEventFrame(BaseModel):
    """JSON frame streamed over WebSocket /ws."""

    topic: str
    seq: int
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)
