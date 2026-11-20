"""Provider protocols, shared types, and logging helpers."""

from __future__ import annotations

from dataclasses import dataclass
import threading
from typing import Any, Callable, Iterator, Protocol, Sequence, runtime_checkable

from backend.core.logging import LogManager


@dataclass(frozen=True)
class StreamChunk:
    """Incremental chunk produced by a streaming ResponderProvider."""

    text: str
    model_name: str
    ttft_seconds: float
    is_final: bool = False
    cancelled: bool = False


@dataclass(frozen=True)
class ResponderResult:
    """Final response returned by a ResponderProvider."""

    text: str
    model_name: str
    ttft_seconds: float
    elapsed_seconds: float


@runtime_checkable
class TranscriberProvider(Protocol):
    """Protocol for audio-to-text transcription providers."""

    def get_transcription(self, wav_file_path: str) -> str:
        """Transcribe speech from a WAV file path."""
        ...


@runtime_checkable
class ResponderProvider(Protocol):
    """Protocol for AI interview assistant responder providers."""

    active_model: str

    def generate_response(
        self,
        transcript: str,
        on_chunk: Callable[[str, str, float], None] | None = None,
    ) -> tuple[str, str, float]:
        """Generate a response for a transcript, optionally streaming partial text."""
        ...

    def stream_response(self, transcript: str) -> Iterator[StreamChunk]:
        """Yield incremental StreamChunk updates for a transcript."""
        ...

    def send_chat_message_stream(
        self,
        message: str,
        history: Sequence[dict[str, Any] | Any] | None = None,
        transcript_context: str | None = None,
        cancel_event: threading.Event | None = None,
        system_prompt: str | None = None,
        context_files: Sequence[Any] | None = None,
    ) -> Iterator[StreamChunk]:
        """Yield incremental StreamChunk updates for a multi-turn chat message."""
        ...


def emit_log(
    log_manager: LogManager | None,
    level: str,
    source: str,
    message: str,
) -> None:
    """Forward a log message to LogManager when configured."""
    if log_manager is not None:
        log_manager.log_event(level, source, message)


def emit_status(
    log_manager: LogManager | None,
    component: str,
    text: str,
    kind: str = "info",
) -> None:
    """Update component status on LogManager when configured."""
    if log_manager is not None:
        log_manager.set_status(component, text, kind)
