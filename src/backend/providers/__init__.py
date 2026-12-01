"""Speech-to-text and AI responder providers."""

from __future__ import annotations

from backend.core.config import (
    AVAILABLE_CLAUDE_MODELS,
    AVAILABLE_GEMINI_MODELS,
    DEFAULT_CLAUDE_RESPONDER_MODELS,
    DEFAULT_RESPONDER_MODELS,
    AppConfig,
)
from backend.core.events import EventBus
from backend.core.logging import LogManager
from backend.providers.base import ResponderProvider, ResponderResult, StreamChunk, TranscriberProvider
from backend.providers.claude import ClaudeResponder
from backend.providers.gemini import GeminiResponder, GeminiTranscriber
from backend.providers.openai_whisper import OpenAIWhisperTranscriber
from backend.providers.remote_whisper import RemoteWhisperTranscriber
from backend.providers.whisper_local import WhisperLocalTranscriber


def create_transcriber(
    mode: str = "local",
    config: AppConfig | None = None,
    log_manager: LogManager | None = None,
) -> TranscriberProvider:
    """Factory creating a TranscriberProvider for 'local', 'gemini', 'openai', or 'remote'."""
    cfg = config or AppConfig()
    if mode == "local":
        return WhisperLocalTranscriber(
            model_size=cfg.whisper_model_size,
            language=cfg.transcription_language,
            initial_prompt=cfg.whisper_initial_prompt,
            log_manager=log_manager,
        )
    if mode == "gemini":
        return GeminiTranscriber(
            api_key=cfg.gemini_api_key.strip() or None,
            model_name=cfg.gemini_transcriber_model,
            prompt=cfg.gemini_transcriber_prompt,
            log_manager=log_manager,
        )
    if mode == "openai":
        return OpenAIWhisperTranscriber(
            api_key=cfg.openai_api_key.strip() or None,
            language=cfg.transcription_language,
            log_manager=log_manager,
        )
    if mode == "remote":
        return RemoteWhisperTranscriber(
            base_url=cfg.remote_whisper_url,
            model=cfg.remote_whisper_model,
            api_key=cfg.remote_whisper_api_key,
            language=cfg.transcription_language,
            initial_prompt=cfg.whisper_initial_prompt,
            ssh_enabled=cfg.remote_ssh_enabled,
            ssh_host=cfg.remote_ssh_host,
            ssh_port=cfg.remote_ssh_port,
            ssh_local_port=cfg.remote_ssh_local_port,
            ssh_remote_port=cfg.remote_ssh_remote_port,
            ssh_start_command=cfg.remote_ssh_start_command,
            ssh_dir=cfg.remote_ssh_dir,
            log_manager=log_manager,
        )
    raise ValueError(f"Невідомий режим транскрибації: {mode}")


def create_responder(
    provider: str | None = None,
    config: AppConfig | None = None,
    log_manager: LogManager | None = None,
    event_bus: EventBus | None = None,
) -> ResponderProvider:
    """Factory creating a ResponderProvider for 'gemini' or 'claude'."""
    cfg = config or AppConfig()
    raw_provider = provider if provider is not None else cfg.responder_provider
    selected = raw_provider.strip().lower() if isinstance(raw_provider, str) else ""
    if selected not in ("gemini", "claude"):
        raise ValueError(f"Невідомий провайдер відповідей: {raw_provider}")

    active_model = (cfg.active_responder_model or "").strip() or None

    if selected == "claude":
        models = tuple(cfg.claude_responder_models) or DEFAULT_CLAUDE_RESPONDER_MODELS
        if active_model and active_model in AVAILABLE_GEMINI_MODELS and active_model not in models:
            active_model = None
        responder: ResponderProvider = ClaudeResponder(
            api_key=cfg.anthropic_api_key.strip() or None,
            models=models,
            response_interval=cfg.response_interval,
            system_prompt=cfg.interview_system_prompt,
            chat_system_prompt=cfg.chat_system_prompt,
            log_manager=log_manager,
            event_bus=event_bus,
            active_model=active_model,
        )
    else:
        models = tuple(cfg.gemini_responder_models) or DEFAULT_RESPONDER_MODELS
        if active_model and active_model in AVAILABLE_CLAUDE_MODELS and active_model not in models:
            active_model = None
        responder = GeminiResponder(
            api_key=cfg.gemini_api_key.strip() or None,
            models=models,
            response_interval=cfg.response_interval,
            system_prompt=cfg.interview_system_prompt,
            chat_system_prompt=cfg.chat_system_prompt,
            log_manager=log_manager,
            event_bus=event_bus,
            active_model=active_model,
        )

    if hasattr(responder, "set_auto_respond"):
        responder.set_auto_respond(cfg.auto_respond)
    return responder


__all__ = [
    "ClaudeResponder",
    "GeminiResponder",
    "GeminiTranscriber",
    "OpenAIWhisperTranscriber",
    "RemoteWhisperTranscriber",
    "ResponderProvider",
    "ResponderResult",
    "StreamChunk",
    "TranscriberProvider",
    "WhisperLocalTranscriber",
    "create_responder",
    "create_transcriber",
]
