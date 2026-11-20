"""OpenAI Whisper API transcription provider."""

from __future__ import annotations

from typing import Any

from backend.core.config import DEFAULT_TRANSCRIPTION_LANGUAGE, load_api_key
from backend.core.logging import LogManager
from backend.providers.base import emit_log, emit_status


class OpenAIWhisperTranscriber:
    """Speech-to-text provider backed by OpenAI's Whisper API."""

    def __init__(
        self,
        api_key: str | None = None,
        language: str = DEFAULT_TRANSCRIPTION_LANGUAGE,
        model: str = "whisper-1",
        log_manager: LogManager | None = None,
        client: Any = None,
    ) -> None:
        self._log_manager = log_manager
        self.language = language
        self.model = model

        if client is not None:
            self.client = client
        else:
            from openai import OpenAI

            resolved_key = api_key if api_key is not None else load_api_key("OPENAI_API_KEY", "OPENAI_API_KEY")
            if not resolved_key:
                emit_status(self._log_manager, "whisper", "Відсутній API-ключ", "error")
                raise ValueError("OPENAI_API_KEY не знайдено у файлі keys.py або змінних середовища.")
            self.client = OpenAI(api_key=resolved_key)

        emit_status(self._log_manager, "whisper", "Готовий (OpenAI API)", "ok")
        emit_log(self._log_manager, "INFO", "Whisper", "Ініціалізовано OpenAI Whisper API.")

    def get_transcription(self, wav_file_path: str) -> str:
        """Transcribe speech from a WAV file using OpenAI Whisper API."""
        try:
            with open(wav_file_path, "rb") as audio_file:
                result = self.client.audio.transcriptions.create(
                    model=self.model,
                    file=audio_file,
                    language=self.language,
                )
            return (getattr(result, "text", "") or "").strip()
        except Exception as exc:
            emit_log(self._log_manager, "ERROR", "Whisper", f"Помилка запиту до OpenAI Whisper: {exc}")
            return ""
