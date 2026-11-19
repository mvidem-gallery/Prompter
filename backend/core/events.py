"""Thread-safe publish/subscribe EventBus for decoupled backend-UI communication."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
from typing import Any, Callable


TOPIC_ALL = "*"
TOPIC_LOG = "log"
TOPIC_STATUS = "status"
TOPIC_TRANSCRIPT = "transcript"
TOPIC_RESPONSE = "response"
TOPIC_SESSION = "session"


@dataclass(frozen=True)
class AppEvent:
    """Immutable event emitted through EventBus."""

    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    seq: int = 0


EventHandler = Callable[[AppEvent], None]


class EventBus:
    """Thread-safe in-process pub/sub event bus."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[str, list[EventHandler]] = {}
        self._seq = 0

    def subscribe(self, topic: str, handler: EventHandler) -> Callable[[], None]:
        """Register a handler for a topic (or '*' for all topics) and return an unsubscribe callback."""
        with self._lock:
            handlers = self._subscribers.setdefault(topic, [])
            if handler not in handlers:
                handlers.append(handler)
        return lambda: self.unsubscribe(topic, handler)

    def unsubscribe(self, topic: str, handler: EventHandler) -> None:
        """Remove a previously registered handler from a topic."""
        with self._lock:
            handlers = self._subscribers.get(topic)
            if not handlers:
                return
            try:
                handlers.remove(handler)
            except ValueError:
                pass
            if not handlers:
                self._subscribers.pop(topic, None)

    def publish(self, topic: str, payload: dict[str, Any] | None = None, **kwargs: Any) -> AppEvent:
        """Publish an event to matching topic and wildcard subscribers."""
        merged_payload = dict(payload) if payload is not None else {}
        if kwargs:
            merged_payload.update(kwargs)

        with self._lock:
            self._seq += 1
            event = AppEvent(topic=topic, payload=merged_payload, seq=self._seq)
            topic_handlers = list(self._subscribers.get(topic, ()))
            wildcard_handlers = list(self._subscribers.get(TOPIC_ALL, ())) if topic != TOPIC_ALL else []

        for handler in topic_handlers + wildcard_handlers:
            try:
                handler(event)
            except Exception:
                # Isolate subscriber failures so one listener does not break others.
                continue
        return event

    def clear(self, topic: str | None = None) -> None:
        """Remove subscribers for a specific topic or all topics."""
        with self._lock:
            if topic is None:
                self._subscribers.clear()
            else:
                self._subscribers.pop(topic, None)
