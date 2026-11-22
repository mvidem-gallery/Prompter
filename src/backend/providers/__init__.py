"""Speech-to-text and AI responder providers."""

from __future__ import annotations

from backend.core.config import AppConfig
from backend.core.logging import LogManager
from backend.providers.base import ResponderProvider, ResponderResult, StreamChunk, TranscriberProvider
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
            model_name=cfg.gemini_transcriber_model,
            prompt=cfg.gemini_transcriber_prompt,
            log_manager=log_manager,
        )
    if mode == "openai":
        return OpenAIWhisperTranscriber(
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


__all__ = [
    "GeminiResponder",
    "GeminiTranscriber",
    "OpenAIWhisperTranscriber",
    "RemoteWhisperTranscriber",
    "ResponderProvider",
    "ResponderResult",
    "StreamChunk",
    "TranscriberProvider",
    "WhisperLocalTranscriber",
    "create_transcriber",
]
