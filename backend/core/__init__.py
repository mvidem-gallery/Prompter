"""Core infrastructure: configuration, thread-safe event bus, and logging."""

from backend.core.config import AppConfig, load_api_key
from backend.core.events import (
    AppEvent,
    EventBus,
    TOPIC_CHAT,
    emit_chat_chunk,
    emit_chat_cleared,
    emit_chat_error,
    emit_chat_message,
)
from backend.core.logging import LogEntry, LogManager

__all__ = [
    "AppConfig",
    "AppEvent",
    "EventBus",
    "LogEntry",
    "LogManager",
    "TOPIC_CHAT",
    "emit_chat_chunk",
    "emit_chat_cleared",
    "emit_chat_error",
    "emit_chat_message",
    "load_api_key",
]
