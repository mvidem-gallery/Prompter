"""Google Gemini transcription and streaming response providers."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Iterator, Sequence
import uuid

from backend.core.config import (
    DEFAULT_CHAT_SYSTEM_PROMPT,
    DEFAULT_GEMINI_INTERVIEW_PROMPT,
    DEFAULT_GEMINI_TRANSCRIBER_MODEL,
    DEFAULT_INTERVIEW_SYSTEM_PROMPT,
    DEFAULT_RESPONDER_MODELS,
    DEFAULT_TRANSCRIPTION_LANGUAGE,
    load_api_key,
)
from backend.core.events import EventBus, TOPIC_RESPONSE
from backend.core.logging import LogManager
from backend.providers.base import StreamChunk, emit_log, emit_status

_TRANSIENT_ERROR_TOKENS = (
    "503",
    "UNAVAILABLE",
    "429",
    "RESOURCE_EXHAUSTED",
    "404",
    "NOT_FOUND",
    "timed out",
    "Timeout",
)


def _create_genai_client(api_key: str) -> tuple[Any, Any]:
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=12000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    return client, types


def _build_thinking_config(types_mod: Any, model_name: str) -> Any:
    if "2.5" in model_name:
        return types_mod.ThinkingConfig(thinking_budget=0)
    if "lite" in model_name or "3.6" in model_name:
        return types_mod.ThinkingConfig(thinking_level=types_mod.ThinkingLevel.MINIMAL)
    return types_mod.ThinkingConfig(thinking_level=types_mod.ThinkingLevel.LOW)


class GeminiTranscriber:
    """Speech-to-text provider backed by Google Gemini multimodal audio input."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str = DEFAULT_GEMINI_TRANSCRIBER_MODEL,
        prompt: str = DEFAULT_GEMINI_INTERVIEW_PROMPT,
        log_manager: LogManager | None = None,
        client: Any = None,
        types_module: Any = None,
    ) -> None:
        self._log_manager = log_manager
        self.model_name = model_name
        self.prompt = prompt

        if client is not None:
            self.client = client
            if types_module is None:
                from google.genai import types as genai_types

                types_module = genai_types
            self._types = types_module
        else:
            resolved_key = api_key if api_key is not None else load_api_key("GEMINI_API_KEY", "GEMINI_API_KEY")
            if not resolved_key:
                emit_status(self._log_manager, "whisper", "Відсутній API-ключ", "error")
                raise ValueError("GEMINI_API_KEY не знайдено у файлі keys.py або змінних середовища.")
            self.client, self._types = _create_genai_client(resolved_key)

        emit_status(self._log_manager, "whisper", f"Готовий ({self.model_name})", "ok")
        emit_log(
            self._log_manager,
            "INFO",
            "Транскрибатор",
            f"Ініціалізовано Gemini-транскрибатор ({self.model_name}, мова={DEFAULT_TRANSCRIPTION_LANGUAGE}).",
        )

    def get_transcription(self, wav_file_path: str) -> str:
        """Transcribe speech from a WAV file using Gemini."""
        try:
            with open(wav_file_path, "rb") as audio_file:
                audio_bytes = audio_file.read()

            if len(audio_bytes) <= 44:
                return ""

            response = self.client.models.generate_content(
                model=self.model_name,
                contents=[
                    self._types.Part.from_bytes(
                        data=audio_bytes,
                        mime_type="audio/wav",
                    ),
                    self.prompt,
                ],
                config=self._types.GenerateContentConfig(
                    temperature=0.0,
                    thinking_config=_build_thinking_config(self._types, self.model_name),
                ),
            )
            return (response.text or "").strip()
        except Exception as exc:
            emit_log(
                self._log_manager,
                "ERROR",
                "Транскрибатор",
                f"Помилка запиту до Gemini ({self.model_name}): {exc}",
            )
            return ""


class GeminiResponder:
    """Streaming AI interview assistant responder backed by Google Gemini."""

    INITIAL_PLACEHOLDER = "Очікую на репліку співрозмовника для підказки..."
    MAX_CONTEXT_PHRASES = 8

    def __init__(
        self,
        api_key: str | None = None,
        models: Sequence[str] = DEFAULT_RESPONDER_MODELS,
        response_interval: float = 1.0,
        system_prompt: str = DEFAULT_INTERVIEW_SYSTEM_PROMPT,
        chat_system_prompt: str = DEFAULT_CHAT_SYSTEM_PROMPT,
        log_manager: LogManager | None = None,
        event_bus: EventBus | None = None,
        client: Any = None,
        types_module: Any = None,
        active_model: str | None = None,
    ) -> None:
        self._log_manager = log_manager
        self._event_bus = event_bus
        self.system_prompt = system_prompt
        self.chat_system_prompt = chat_system_prompt

        fallback_models = tuple(str(m).strip() for m in models if str(m).strip())
        if not fallback_models:
            raise ValueError("Список моделей Gemini не може бути порожнім.")

        if client is not None:
            self.client = client
            if types_module is None:
                from google.genai import types as genai_types

                types_module = genai_types
            self._types = types_module
        else:
            resolved_key = api_key if api_key is not None else load_api_key("GEMINI_API_KEY", "GEMINI_API_KEY")
            if not resolved_key:
                emit_status(self._log_manager, "gemini", "Відсутній API-ключ", "error")
                raise ValueError("GEMINI_API_KEY не знайдено у файлі keys.py або змінних середовища.")
            self.client, self._types = _create_genai_client(resolved_key)

        self._fallback_models = fallback_models
        self._preferred_model: str | None = self._normalize_model_name(active_model)
        self.models = self._ordered_models(self._preferred_model)
        self.active_model = self.models[0]
        self.response_interval = max(0.0, float(response_interval))
        self.auto_respond = True

        self._lock = threading.Lock()
        self._response = self.INITIAL_PLACEHOLDER
        self._status = f"Готовий ({self.active_model})"
        self._last_processed_transcript = ""
        self._manual_trigger_event = threading.Event()

        emit_status(self._log_manager, "gemini", f"Готовий ({self.active_model})", "ok")
        emit_log(
            self._log_manager,
            "INFO",
            "Gemini",
            f"Асистент ініціалізований (активна модель: {self.active_model}).",
        )

    @staticmethod
    def _normalize_model_name(model_name: str | None) -> str | None:
        if isinstance(model_name, str):
            cleaned = model_name.strip()
            return cleaned if cleaned else None
        return None

    def _ordered_models(self, preferred: str | None) -> tuple[str, ...]:
        if not preferred:
            return self._fallback_models
        return (preferred,) + tuple(m for m in self._fallback_models if m != preferred)

    def set_active_model(self, model_name: str | None) -> str:
        """Prioritize model_name ahead of fallback models (or reset to defaults if empty/None)."""
        preferred = self._normalize_model_name(model_name)
        with self._lock:
            self._preferred_model = preferred
            self.models = self._ordered_models(preferred)
            self.active_model = self.models[0]
            self._status = f"Готовий ({self.active_model})"
            selected = self.active_model
        emit_status(self._log_manager, "gemini", f"Готовий ({selected})", "ok")
        emit_log(self._log_manager, "INFO", "Gemini", f"Активну модель змінено на {selected}.")
        return selected

    def get_response(self) -> str:
        with self._lock:
            return self._response

    def get_status(self) -> str:
        with self._lock:
            return self._status

    def set_auto_respond(self, enabled: bool) -> None:
        with self._lock:
            self.auto_respond = bool(enabled)
        state_text = "увімкнено" if self.auto_respond else "вимкнено"
        emit_log(self._log_manager, "INFO", "Gemini", f"Автоматичні відповіді {state_text}.")

    def update_response_interval(self, interval: float) -> None:
        with self._lock:
            self.response_interval = max(0.0, float(interval))

    def clear_response(self) -> None:
        with self._lock:
            self._response = self.INITIAL_PLACEHOLDER
            self._status = f"Очищено ({self.active_model})"
            self._last_processed_transcript = ""
        emit_status(self._log_manager, "gemini", f"Готовий ({self.active_model})", "ok")
        emit_log(self._log_manager, "INFO", "Gemini", "Відповідь та історію запитів очищено.")
        if self._event_bus is not None:
            self._event_bus.publish(
                TOPIC_RESPONSE,
                {"text": self.INITIAL_PLACEHOLDER, "model_name": self.active_model, "is_final": True, "cleared": True},
            )

    def request_manual_response(self) -> None:
        emit_log(self._log_manager, "INFO", "Gemini", "Запит на миттєву генерацію відповіді.")
        self._manual_trigger_event.set()

    def _build_config(self, model_name: str) -> Any:
        return self._types.GenerateContentConfig(
            system_instruction=self.system_prompt,
            temperature=0.2,
            max_output_tokens=450,
            thinking_config=_build_thinking_config(self._types, model_name),
        )

    def _build_chat_config(self, model_name: str, system_prompt: str | None = None) -> Any:
        return self._types.GenerateContentConfig(
            system_instruction=system_prompt if system_prompt is not None else self.chat_system_prompt,
            temperature=0.3,
            max_output_tokens=2048,
            thinking_config=_build_thinking_config(self._types, model_name),
        )

    def _build_prompt(self, transcript: str) -> str:
        return (
            "Транскрипт співрозмовника (від давніших реплік до найновіших):\n\n"
            f"{transcript}\n\n"
            "Коротка відповідь-підказка:"
        )

    @staticmethod
    def _build_chat_contents(
        message: str,
        history: Sequence[dict[str, Any] | Any] | None = None,
        transcript_context: str | None = None,
        context_files: Sequence[Any] | None = None,
        types_module: Any | None = None,
    ) -> list[dict[str, Any]]:
        contents: list[dict[str, Any]] = []
        if history:
            for item in history:
                if isinstance(item, dict):
                    raw_role = str(item.get("role", "user")).strip().lower()
                    raw_text = str(item.get("text") or item.get("content") or "").strip()
                else:
                    raw_role = str(getattr(item, "role", "user")).strip().lower()
                    raw_text = str(getattr(item, "text", "") or "").strip()
                if not raw_text:
                    continue
                role = "model" if raw_role in ("assistant", "model") else "user"
                contents.append({"role": role, "parts": [{"text": raw_text}]})

        text_file_blocks: list[str] = []
        multimodal_parts: list[Any] = []
        if context_files:
            resolved_types = types_module
            for ctx_file in context_files:
                if isinstance(ctx_file, dict):
                    enabled = bool(ctx_file.get("enabled", True))
                    is_multimodal = bool(ctx_file.get("is_multimodal", False))
                    file_name = str(ctx_file.get("name", "file"))
                    mime_type = str(ctx_file.get("mime_type", "application/octet-stream"))
                    text_content = ctx_file.get("text_content")
                    raw_bytes = ctx_file.get("raw_bytes")
                else:
                    enabled = bool(getattr(ctx_file, "enabled", True))
                    is_multimodal = bool(getattr(ctx_file, "is_multimodal", False))
                    file_name = str(getattr(ctx_file, "name", "file"))
                    mime_type = str(getattr(ctx_file, "mime_type", "application/octet-stream"))
                    text_content = getattr(ctx_file, "text_content", None)
                    raw_bytes = getattr(ctx_file, "raw_bytes", None)

                if not enabled:
                    continue

                if is_multimodal and raw_bytes is not None:
                    if resolved_types is None:
                        try:
                            from google.genai import types as genai_types

                            resolved_types = genai_types
                        except Exception:
                            resolved_types = None
                    if resolved_types is not None and hasattr(resolved_types, "Part"):
                        multimodal_parts.append(
                            resolved_types.Part.from_bytes(data=raw_bytes, mime_type=mime_type)
                        )
                    else:
                        multimodal_parts.append({"inline_data": {"mime_type": mime_type, "data": raw_bytes}})
                elif text_content is not None:
                    text_file_blocks.append(f"[Attached File: {file_name}]\n{text_content}\n[/Attached File]")

        clean_message = message.strip()
        clean_context = (transcript_context or "").strip()
        user_sections: list[str] = []
        if text_file_blocks:
            user_sections.append("\n\n".join(text_file_blocks))
        if clean_context:
            user_sections.append(f"Контекст транскрипту співрозмовника:\n{clean_context}")
        if user_sections:
            user_sections.append(f"Запит користувача:\n{clean_message}")
            user_text = "\n\n".join(user_sections)
        else:
            user_text = clean_message

        user_parts: list[Any] = [{"text": user_text}]
        user_parts.extend(multimodal_parts)
        contents.append({"role": "user", "parts": user_parts})
        return contents

    def _stream_contents(
        self,
        contents: Any,
        config_builder: Callable[[str], Any],
        cancel_event: threading.Event | None = None,
        log_label: str = "Потоковий запит",
    ) -> Iterator[StreamChunk]:
        """Stream chunks across fallback models with optional cooperative cancellation."""
        if cancel_event is not None and cancel_event.is_set():
            yield StreamChunk(
                text="",
                model_name=self.active_model,
                ttft_seconds=0.0,
                is_final=True,
                cancelled=True,
            )
            return

        last_error: Exception | None = None
        with self._lock:
            models_to_try = self.models

        for model_name in models_to_try:
            try:
                t0 = time.time()
                emit_log(self._log_manager, "INFO", "Gemini", f"{log_label} до {model_name}...")
                parts: list[str] = []
                first_chunk_time: float | None = None

                for chunk in self.client.models.generate_content_stream(
                    model=model_name,
                    contents=contents,
                    config=config_builder(model_name),
                ):
                    if cancel_event is not None and cancel_event.is_set():
                        ttft = first_chunk_time if first_chunk_time is not None else (time.time() - t0)
                        emit_log(self._log_manager, "INFO", "Gemini", f"Запит до {model_name} скасовано.")
                        emit_status(self._log_manager, "gemini", f"Готовий ({self.active_model})", "ok")
                        yield StreamChunk(
                            text="".join(parts).strip(),
                            model_name=model_name,
                            ttft_seconds=ttft,
                            is_final=True,
                            cancelled=True,
                        )
                        return

                    chunk_text = getattr(chunk, "text", None)
                    if chunk_text:
                        if first_chunk_time is None:
                            first_chunk_time = time.time() - t0
                            emit_status(
                                self._log_manager,
                                "gemini",
                                f"Пише {model_name} ({first_chunk_time:.1f} с)...",
                                "busy",
                            )
                        parts.append(chunk_text)
                        partial = "".join(parts).strip()
                        if partial:
                            yield StreamChunk(
                                text=partial,
                                model_name=model_name,
                                ttft_seconds=first_chunk_time,
                                is_final=False,
                            )

                if cancel_event is not None and cancel_event.is_set():
                    ttft = first_chunk_time if first_chunk_time is not None else (time.time() - t0)
                    yield StreamChunk(
                        text="".join(parts).strip(),
                        model_name=model_name,
                        ttft_seconds=ttft,
                        is_final=True,
                        cancelled=True,
                    )
                    return

                full_text = "".join(parts).strip()
                if full_text:
                    with self._lock:
                        self.active_model = model_name
                    ttft = first_chunk_time if first_chunk_time is not None else (time.time() - t0)
                    yield StreamChunk(
                        text=full_text,
                        model_name=model_name,
                        ttft_seconds=ttft,
                        is_final=True,
                    )
                    return
            except Exception as exc:
                last_error = exc
                err_str = str(exc)
                if any(code in err_str for code in _TRANSIENT_ERROR_TOKENS):
                    emit_log(
                        self._log_manager,
                        "WARNING",
                        "Gemini",
                        f"Модель {model_name} не відповіла вчасно ({err_str[:100]}), перемикаюсь на наступну...",
                    )
                    continue
                raise

        raise RuntimeError(f"Усі моделі Gemini тимчасово недоступні: {last_error}")

    def stream_response(self, transcript: str) -> Iterator[StreamChunk]:
        """Stream partial and final response chunks, falling back across configured models."""
        prompt = self._build_prompt(transcript)
        return self._stream_contents(
            contents=prompt,
            config_builder=self._build_config,
            log_label="Потоковий запит",
        )

    def send_chat_message_stream(
        self,
        message: str,
        history: Sequence[dict[str, Any] | Any] | None = None,
        transcript_context: str | None = None,
        cancel_event: threading.Event | None = None,
        system_prompt: str | None = None,
        context_files: Sequence[Any] | None = None,
    ) -> Iterator[StreamChunk]:
        """Stream a multi-turn chat response with optional transcript/file context and cancellation."""
        if not message or not message.strip():
            raise ValueError("Повідомлення чату не може бути порожнім.")
        contents = self._build_chat_contents(
            message=message,
            history=history,
            transcript_context=transcript_context,
            context_files=context_files,
            types_module=self._types,
        )
        return self._stream_contents(
            contents=contents,
            config_builder=lambda m: self._build_chat_config(m, system_prompt=system_prompt),
            cancel_event=cancel_event,
            log_label="Чат-запит",
        )

    def generate_response(
        self,
        transcript: str,
        on_chunk: Callable[[str, str, float], None] | None = None,
    ) -> tuple[str, str, float]:
        """Generate a complete response, invoking on_chunk for each streamed partial update."""
        final_chunk: StreamChunk | None = None
        for item in self.stream_response(transcript):
            if not item.is_final:
                if on_chunk is not None:
                    on_chunk(item.text, item.model_name, item.ttft_seconds)
            else:
                final_chunk = item

        if final_chunk is None:
            raise RuntimeError("Gemini не повернув відповіді.")
        return final_chunk.text, final_chunk.model_name, final_chunk.ttft_seconds

    def respond_to_transcriber(
        self,
        transcriber: Any,
        stop_event: threading.Event | None = None,
    ) -> None:
        """Background loop reacting to transcript changes or manual triggers."""
        emit_log(self._log_manager, "INFO", "Gemini", "Фоновий потік асистента запущено.")
        while stop_event is None or not stop_event.is_set():
            manual = self._manual_trigger_event.is_set()
            changed = transcriber.transcript_changed_event.is_set()

            if not manual and not changed:
                transcriber.transcript_changed_event.wait(timeout=0.15)
                if not self._manual_trigger_event.is_set() and not transcriber.transcript_changed_event.is_set():
                    continue

            if stop_event is not None and stop_event.is_set():
                break

            manual = self._manual_trigger_event.is_set()
            with self._lock:
                auto_enabled = self.auto_respond
                interval = self.response_interval

            if not manual and not auto_enabled:
                transcriber.transcript_changed_event.clear()
                time.sleep(0.15)
                continue

            if not manual and interval > 0:
                time.sleep(min(interval, 0.35))

            self._manual_trigger_event.clear()
            transcriber.transcript_changed_event.clear()

            transcript = transcriber.get_chronological_transcript(
                max_phrases=self.MAX_CONTEXT_PHRASES
            ).strip()
            if not transcript:
                if manual:
                    emit_log(self._log_manager, "WARNING", "Gemini", "Транскрипт порожній — нічого аналізувати.")
                continue

            with self._lock:
                if not manual and transcript == self._last_processed_transcript:
                    continue
                self._status = "Звертаюсь до Gemini..."

            emit_status(self._log_manager, "gemini", "З'єднання...", "busy")

            response_id = uuid.uuid4().hex[:12]

            def _on_stream_chunk(partial_text: str, model_name: str, ttft: float) -> None:
                if partial_text:
                    with self._lock:
                        self._response = partial_text
                        self._status = f"{model_name} • старт {ttft:.1f} с..."
                    if self._event_bus is not None:
                        self._event_bus.publish(
                            TOPIC_RESPONSE,
                            {
                                "response_id": response_id,
                                "text": partial_text,
                                "model_name": model_name,
                                "ttft_seconds": ttft,
                                "is_final": False,
                            },
                        )

            try:
                start_time = time.time()
                answer, used_model, ttft = self.generate_response(transcript, on_chunk=_on_stream_chunk)
                elapsed = time.time() - start_time
                with self._lock:
                    self._response = answer
                    self._last_processed_transcript = transcript
                    self._status = f"{used_model} • {ttft:.1f}/{elapsed:.1f} с"
                emit_status(self._log_manager, "gemini", f"{used_model} ({elapsed:.1f} с)", "ok")
                emit_log(
                    self._log_manager,
                    "INFO",
                    "Gemini",
                    f"Відповідь від {used_model}: 1-й токен {ttft:.2f} с, "
                    f"усього {elapsed:.2f} с ({len(answer)} симв.).",
                )
                if self._event_bus is not None:
                    self._event_bus.publish(
                        TOPIC_RESPONSE,
                        {
                            "response_id": response_id,
                            "text": answer,
                            "model_name": used_model,
                            "ttft_seconds": ttft,
                            "elapsed_seconds": elapsed,
                            "is_final": True,
                        },
                    )
            except Exception as exc:
                emit_log(self._log_manager, "ERROR", "Gemini", f"Не вдалося згенерувати відповідь: {exc}")
                with self._lock:
                    self._status = "Помилка запиту"
                emit_status(self._log_manager, "gemini", "Помилка запиту", "error")

            if not manual and interval > 0.35:
                remaining_wait = interval - 0.35
                steps = int(remaining_wait / 0.15)
                for _ in range(steps):
                    if self._manual_trigger_event.is_set() or (stop_event is not None and stop_event.is_set()):
                        break
                    time.sleep(0.15)
