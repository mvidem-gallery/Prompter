"""Thread-safe structured logging and component status manager."""

from __future__ import annotations

import collections
from dataclasses import dataclass
from datetime import datetime
import logging
import threading
from typing import Any

from backend.core.events import EventBus, TOPIC_LOG, TOPIC_STATUS

MAX_LOG_ENTRIES = 1000

_LEVEL_LABELS = {
    "INFO": "ІНФО",
    "WARNING": "ПОПЕРЕДЖЕННЯ",
    "ERROR": "ПОМИЛКА",
    "DEBUG": "ДЕБАГ",
}

DEFAULT_STATUSES: dict[str, dict[str, str]] = {
    "audio": {"text": "Ініціалізація...", "kind": "busy"},
    "whisper": {"text": "Очікування...", "kind": "idle"},
    "gemini": {"text": "Очікування...", "kind": "idle"},
}


@dataclass(frozen=True)
class LogEntry:
    """Single formatted log record."""

    seq: int
    level: str
    source: str
    message: str
    timestamp: str
    formatted: str

    def as_tuple(self) -> tuple[int, str, str]:
        """Return (seq, level, formatted) tuple compatible with legacy UI polling."""
        return (self.seq, self.level, self.formatted)


class LogManager:
    """Instance-based, thread-safe log buffer and component status tracker."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        max_entries: int = MAX_LOG_ENTRIES,
        logger_name: str = "prompter",
        emit_to_stdlib: bool = True,
    ) -> None:
        self._lock = threading.Lock()
        self._entries: collections.deque[LogEntry] = collections.deque(maxlen=max_entries)
        self._next_seq = 1
        self._statuses: dict[str, dict[str, str]] = {
            k: dict(v) for k, v in DEFAULT_STATUSES.items()
        }
        self.event_bus = event_bus
        self.emit_to_stdlib = emit_to_stdlib

        self._logger = logging.getLogger(logger_name)
        if emit_to_stdlib and not self._logger.handlers:
            self._logger.setLevel(logging.INFO)
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)
            self._logger.propagate = False

    def log_event(self, level: str, source: str, message: str) -> LogEntry:
        """Record a log entry, forward to stdlib logger, and publish on EventBus."""
        level_upper = level.upper()
        level_label = _LEVEL_LABELS.get(level_upper, level_upper)
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [{level_label}] [{source}] {message}"

        with self._lock:
            entry = LogEntry(
                seq=self._next_seq,
                level=level_upper,
                source=source,
                message=message,
                timestamp=timestamp,
                formatted=formatted,
            )
            self._entries.append(entry)
            self._next_seq += 1

        if self.emit_to_stdlib:
            log_method = getattr(self._logger, level_upper.lower(), self._logger.info)
            log_method(formatted)

        if self.event_bus is not None:
            self.event_bus.publish(
                TOPIC_LOG,
                {
                    "seq": entry.seq,
                    "level": entry.level,
                    "source": entry.source,
                    "message": entry.message,
                    "timestamp": entry.timestamp,
                    "formatted": entry.formatted,
                },
            )
        return entry

    def log_info(self, source: str, message: str) -> LogEntry:
        return self.log_event("INFO", source, message)

    def log_warn(self, source: str, message: str) -> LogEntry:
        return self.log_event("WARNING", source, message)

    def log_error(self, source: str, message: str) -> LogEntry:
        return self.log_event("ERROR", source, message)

    def log_debug(self, source: str, message: str) -> LogEntry:
        return self.log_event("DEBUG", source, message)

    def get_entries_since(self, last_seq: int) -> tuple[list[LogEntry], int]:
        """Return LogEntry objects with seq > last_seq and the latest sequence number."""
        with self._lock:
            new_items = [entry for entry in self._entries if entry.seq > last_seq]
            latest_seq = self._entries[-1].seq if self._entries else last_seq
            return new_items, latest_seq

    def get_logs_since(self, last_seq: int) -> tuple[list[tuple[int, str, str]], int]:
        """Return (seq, level, formatted) tuples with seq > last_seq."""
        entries, latest_seq = self.get_entries_since(last_seq)
        return [entry.as_tuple() for entry in entries], latest_seq

    def get_all_logs_text(self) -> str:
        with self._lock:
            return "\n".join(entry.formatted for entry in self._entries)

    def clear_logs(self) -> None:
        with self._lock:
            self._entries.clear()

    def set_status(self, component: str, text: str, kind: str = "info") -> None:
        """Update a component's status badge and publish a status event."""
        status_payload: dict[str, Any] = {"component": component, "text": text, "kind": kind}
        with self._lock:
            self._statuses[component] = {"text": text, "kind": kind}
        if self.event_bus is not None:
            self.event_bus.publish(TOPIC_STATUS, status_payload)

    def get_statuses(self) -> dict[str, dict[str, str]]:
        with self._lock:
            return {k: dict(v) for k, v in self._statuses.items()}
