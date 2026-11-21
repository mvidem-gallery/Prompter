"""In-memory and JSON-persisted session store for transcripts and AI responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
from typing import Any
import uuid

from backend.core.events import EventBus, TOPIC_SESSION


def _parse_dt(value: str | datetime | None) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        return datetime.fromisoformat(value)
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class TranscriptEntry:
    """Single recognized utterance in a session."""

    speaker: str
    text: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "speaker": self.speaker,
            "text": self.text,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TranscriptEntry:
        return cls(
            speaker=str(data.get("speaker", "")),
            text=str(data.get("text", "")),
            timestamp=_parse_dt(data.get("timestamp")),
        )


@dataclass(frozen=True)
class ResponseEntry:
    """Single AI assistant response in a session."""

    text: str
    model_name: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ttft_seconds: float = 0.0
    elapsed_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "model_name": self.model_name,
            "timestamp": self.timestamp.isoformat(),
            "ttft_seconds": self.ttft_seconds,
            "elapsed_seconds": self.elapsed_seconds,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResponseEntry:
        return cls(
            text=str(data.get("text", "")),
            model_name=str(data.get("model_name", "")),
            timestamp=_parse_dt(data.get("timestamp")),
            ttft_seconds=float(data.get("ttft_seconds", 0.0)),
            elapsed_seconds=float(data.get("elapsed_seconds", 0.0)),
        )


@dataclass(frozen=True)
class ChatMessage:
    """Single message in a multi-turn AI chat conversation."""

    role: str
    text: str
    model_name: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ttft_seconds: float = 0.0
    elapsed_seconds: float = 0.0
    cancelled: bool = False
    message_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "text": self.text,
            "model_name": self.model_name,
            "timestamp": self.timestamp.isoformat(),
            "ttft_seconds": self.ttft_seconds,
            "elapsed_seconds": self.elapsed_seconds,
            "cancelled": self.cancelled,
            "message_id": self.message_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChatMessage:
        return cls(
            role=str(data.get("role", "user")),
            text=str(data.get("text", "")),
            model_name=str(data.get("model_name", "")),
            timestamp=_parse_dt(data.get("timestamp")),
            ttft_seconds=float(data.get("ttft_seconds", 0.0)),
            elapsed_seconds=float(data.get("elapsed_seconds", 0.0)),
            cancelled=bool(data.get("cancelled", False)),
            message_id=str(data.get("message_id") or uuid.uuid4().hex[:12]),
        )


@dataclass
class SessionData:
    """Serializable snapshot of an interview session."""

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    transcripts: list[TranscriptEntry] = field(default_factory=list)
    responses: list[ResponseEntry] = field(default_factory=list)
    chat_messages: list[ChatMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat(),
            "transcripts": [entry.to_dict() for entry in self.transcripts],
            "responses": [entry.to_dict() for entry in self.responses],
            "chat_messages": [msg.to_dict() for msg in self.chat_messages],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SessionData:
        return cls(
            session_id=str(data.get("session_id") or uuid.uuid4().hex[:12]),
            created_at=_parse_dt(data.get("created_at")),
            transcripts=[TranscriptEntry.from_dict(item) for item in data.get("transcripts", [])],
            responses=[ResponseEntry.from_dict(item) for item in data.get("responses", [])],
            chat_messages=[ChatMessage.from_dict(item) for item in data.get("chat_messages", [])],
            metadata=dict(data.get("metadata", {})),
        )


class SessionStore:
    """Thread-safe manager for the active session and JSON persistence."""

    def __init__(
        self,
        session: SessionData | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._session = session or SessionData()
        self._event_bus = event_bus

    @property
    def session_id(self) -> str:
        with self._lock:
            return self._session.session_id

    def snapshot(self) -> SessionData:
        """Return a shallow copy of the current SessionData."""
        with self._lock:
            return SessionData(
                session_id=self._session.session_id,
                created_at=self._session.created_at,
                transcripts=list(self._session.transcripts),
                responses=list(self._session.responses),
                chat_messages=list(self._session.chat_messages),
                metadata=dict(self._session.metadata),
            )

    def add_transcript(
        self,
        speaker: str,
        text: str,
        timestamp: datetime | None = None,
        replace_last: bool = False,
    ) -> TranscriptEntry:
        entry = TranscriptEntry(
            speaker=speaker,
            text=text,
            timestamp=timestamp or datetime.now(timezone.utc),
        )
        replaced = False
        with self._lock:
            if (
                replace_last
                and self._session.transcripts
                and self._session.transcripts[-1].speaker == speaker
            ):
                self._session.transcripts[-1] = entry
                replaced = True
            else:
                self._session.transcripts.append(entry)
        if self._event_bus is not None:
            event_type = "transcript_updated" if replaced else "transcript_added"
            self._event_bus.publish(TOPIC_SESSION, {"type": event_type, **entry.to_dict()})
        return entry

    def clear_transcripts(self) -> None:
        """Clear all transcript entries in the active session while keeping chat messages."""
        with self._lock:
            self._session.transcripts.clear()
            session_id = self._session.session_id
        if self._event_bus is not None:
            self._event_bus.publish(TOPIC_SESSION, {"type": "transcript_cleared", "session_id": session_id})

    def add_response(
        self,
        text: str,
        model_name: str,
        ttft_seconds: float = 0.0,
        elapsed_seconds: float = 0.0,
        timestamp: datetime | None = None,
    ) -> ResponseEntry:
        entry = ResponseEntry(
            text=text,
            model_name=model_name,
            timestamp=timestamp or datetime.now(timezone.utc),
            ttft_seconds=ttft_seconds,
            elapsed_seconds=elapsed_seconds,
        )
        with self._lock:
            self._session.responses.append(entry)
        if self._event_bus is not None:
            self._event_bus.publish(TOPIC_SESSION, {"type": "response_added", **entry.to_dict()})
        return entry

    def add_chat_message(
        self,
        role: str,
        text: str,
        model_name: str = "",
        ttft_seconds: float = 0.0,
        elapsed_seconds: float = 0.0,
        cancelled: bool = False,
        message_id: str | None = None,
        timestamp: datetime | None = None,
    ) -> ChatMessage:
        """Append a chat message to the active session and emit TOPIC_SESSION."""
        entry = ChatMessage(
            role=role,
            text=text,
            model_name=model_name,
            timestamp=timestamp or datetime.now(timezone.utc),
            ttft_seconds=ttft_seconds,
            elapsed_seconds=elapsed_seconds,
            cancelled=cancelled,
            message_id=message_id or uuid.uuid4().hex[:12],
        )
        with self._lock:
            self._session.chat_messages.append(entry)
        if self._event_bus is not None:
            self._event_bus.publish(TOPIC_SESSION, {"type": "chat_message_added", **entry.to_dict()})
        return entry

    def clear_chat(self) -> None:
        """Clear all chat messages in the active session while keeping transcripts."""
        with self._lock:
            self._session.chat_messages.clear()
            session_id = self._session.session_id
        if self._event_bus is not None:
            self._event_bus.publish(TOPIC_SESSION, {"type": "chat_cleared", "session_id": session_id})

    def clear(self, new_session_id: str | None = None) -> None:
        with self._lock:
            self._session = SessionData(
                session_id=new_session_id or uuid.uuid4().hex[:12],
            )
        if self._event_bus is not None:
            self._event_bus.publish(TOPIC_SESSION, {"type": "session_cleared", "session_id": self._session.session_id})

    def save(self, path_or_dir: str | Path) -> Path:
        """Persist the current session as JSON to a file path or directory."""
        target = Path(path_or_dir)
        data = self.snapshot()
        if target.suffix.lower() != ".json":
            target.mkdir(parents=True, exist_ok=True)
            target = target / f"session_{data.session_id}.json"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)

        target.write_text(
            json.dumps(data.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return target

    @classmethod
    def load(cls, path: str | Path, event_bus: EventBus | None = None) -> SessionStore:
        """Load a SessionStore from a previously saved JSON file."""
        source = Path(path)
        raw = json.loads(source.read_text(encoding="utf-8"))
        return cls(session=SessionData.from_dict(raw), event_bus=event_bus)

    @staticmethod
    def list_sessions(directory: str | Path) -> list[Path]:
        """List saved session JSON files in a directory sorted newest first."""
        root = Path(directory)
        if not root.is_dir():
            return []
        return sorted(root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
