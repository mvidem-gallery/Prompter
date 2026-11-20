"""In-memory context file store for chat prompt and multimodal injection."""

from __future__ import annotations

from dataclasses import dataclass
import mimetypes
from pathlib import PurePosixPath
import re
import threading
from typing import Any
import uuid


MAX_CONTEXT_FILE_BYTES = 10 * 1024 * 1024  # 10 MB per-file limit

MULTIMODAL_MIME_BY_EXT: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

_UNSAFE_FILENAME_CHARS_RE = re.compile(r"[\x00-\x1f\x7f<>:\"/\\|?*]+")


class ContextFileError(ValueError):
    """Validation error raised when adding a context file."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def sanitize_filename(filename: str | None, fallback: str = "context.txt") -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    raw = (filename or "").replace("\\", "/").strip()
    base = PurePosixPath(raw).name if raw else ""
    cleaned = _UNSAFE_FILENAME_CHARS_RE.sub("_", base).strip(" .")
    if not cleaned:
        return fallback
    return cleaned[:255]


def _resolve_text_mime(filename: str, content_type: str | None) -> str:
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if ct and ct != "application/octet-stream":
            return ct
    guessed, _ = mimetypes.guess_type(filename)
    if guessed:
        return guessed
    return "text/plain"


@dataclass
class ContextFile:
    """Uploaded file attached to the active chat session."""

    id: str
    name: str
    mime_type: str
    size_bytes: int
    enabled: bool = True
    is_multimodal: bool = False
    text_content: str | None = None
    raw_bytes: bytes | None = None

    def to_meta_dict(self) -> dict[str, Any]:
        """Return JSON-serializable metadata (without file payload bytes)."""
        return {
            "id": self.id,
            "name": self.name,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "enabled": self.enabled,
        }


class ContextFileStore:
    """Thread-safe in-memory store for uploaded chat context files."""

    def __init__(self, max_file_bytes: int = MAX_CONTEXT_FILE_BYTES) -> None:
        self._lock = threading.Lock()
        self._files: list[ContextFile] = []
        self._max_file_bytes = max_file_bytes

    def add_file(
        self,
        filename: str,
        data: bytes,
        content_type: str | None = None,
    ) -> ContextFile:
        """Validate, normalize, and store an uploaded context file."""
        if not isinstance(data, (bytes, bytearray)):
            raise ContextFileError("Некоректний вміст файлу.", status_code=400)

        raw = bytes(data)
        size_bytes = len(raw)
        if size_bytes > self._max_file_bytes:
            max_mb = self._max_file_bytes // (1024 * 1024)
            raise ContextFileError(
                f"Файл перевищує ліміт у {max_mb} МБ.",
                status_code=413,
            )

        safe_name = sanitize_filename(filename)
        ext = PurePosixPath(safe_name).suffix.lower()

        if ext in MULTIMODAL_MIME_BY_EXT:
            entry = ContextFile(
                id=uuid.uuid4().hex[:12],
                name=safe_name,
                mime_type=MULTIMODAL_MIME_BY_EXT[ext],
                size_bytes=size_bytes,
                enabled=True,
                is_multimodal=True,
                raw_bytes=raw,
            )
        else:
            if b"\x00" in raw:
                raise ContextFileError(
                    f"Непідтримуваний бінарний формат файлу '{safe_name}'. Підтримуються UTF-8 текст/код та .pdf, .png, .jpg, .jpeg, .webp.",
                    status_code=400,
                )
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ContextFileError(
                    f"Файл '{safe_name}' має бути в кодуванні UTF-8 або мати формат .pdf, .png, .jpg, .jpeg, .webp.",
                    status_code=400,
                ) from exc

            entry = ContextFile(
                id=uuid.uuid4().hex[:12],
                name=safe_name,
                mime_type=_resolve_text_mime(safe_name, content_type),
                size_bytes=size_bytes,
                enabled=True,
                is_multimodal=False,
                text_content=text,
            )

        with self._lock:
            self._files.append(entry)
        return entry

    def list_files(self) -> list[ContextFile]:
        """Return a snapshot list of all stored context files."""
        with self._lock:
            return list(self._files)

    def list_meta(self) -> list[dict[str, Any]]:
        """Return metadata dicts for all stored context files."""
        with self._lock:
            return [item.to_meta_dict() for item in self._files]

    def get_enabled_files(self) -> list[ContextFile]:
        """Return a snapshot list of currently enabled context files."""
        with self._lock:
            return [item for item in self._files if item.enabled]

    def set_enabled(self, file_id: str, enabled: bool) -> ContextFile | None:
        """Toggle the enabled flag for a stored context file."""
        with self._lock:
            for item in self._files:
                if item.id == file_id:
                    item.enabled = bool(enabled)
                    return item
        return None

    def remove_file(self, file_id: str) -> bool:
        """Remove a context file by ID; returns True if found and removed."""
        with self._lock:
            for idx, item in enumerate(self._files):
                if item.id == file_id:
                    self._files.pop(idx)
                    return True
        return False

    def clear(self) -> int:
        """Remove all context files and return the number removed."""
        with self._lock:
            count = len(self._files)
            self._files.clear()
            return count
