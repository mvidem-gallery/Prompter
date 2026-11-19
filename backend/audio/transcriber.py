"""Threaded audio queue consumer and rolling transcript manager."""

from __future__ import annotations

from datetime import datetime, timedelta
from heapq import merge
import io
import os
import queue
import tempfile
import threading
import time
from typing import Any
import wave

from backend.core.config import AppConfig
from backend.core.events import EventBus, TOPIC_TRANSCRIPT
from backend.core.logging import LogManager
from backend.providers.base import TranscriberProvider, emit_log, emit_status

MIC_SPEAKER_LABEL = "Ви"
REMOTE_SPEAKER_LABEL = "Співрозмовник"


class AudioTranscriber:
    """Consumes mic/speaker audio queues and maintains a rolling dual-speaker transcript."""

    def __init__(
        self,
        mic_source: Any,
        speaker_source: Any,
        model: TranscriberProvider,
        config: AppConfig | None = None,
        log_manager: LogManager | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        cfg = config or AppConfig()
        self._lock = threading.Lock()
        self._log_manager = log_manager
        self._event_bus = event_bus

        self.phrase_timeout = cfg.phrase_timeout
        self.max_phrases = cfg.max_phrases
        self.max_phrase_seconds = cfg.max_phrase_seconds

        self.transcript_data: dict[str, list[tuple[str, datetime]]] = {
            MIC_SPEAKER_LABEL: [],
            REMOTE_SPEAKER_LABEL: [],
        }
        self.transcript_changed_event = threading.Event()
        self.audio_model = model
        self.paused = False
        self.audio_sources: dict[str, dict[str, Any]] = {}

        if mic_source is not None:
            self.audio_sources[MIC_SPEAKER_LABEL] = {
                "sample_rate": mic_source.SAMPLE_RATE,
                "sample_width": mic_source.SAMPLE_WIDTH,
                "channels": mic_source.channels,
                "last_sample": bytes(),
                "last_spoken": None,
                "new_phrase": True,
                "process_data_func": self.process_mic_data,
            }

        if speaker_source is not None:
            self.audio_sources[REMOTE_SPEAKER_LABEL] = {
                "sample_rate": speaker_source.SAMPLE_RATE,
                "sample_width": speaker_source.SAMPLE_WIDTH,
                "channels": speaker_source.channels,
                "last_sample": bytes(),
                "last_spoken": None,
                "new_phrase": True,
                "process_data_func": self.process_speaker_data,
            }

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = bool(paused)
        if self.paused:
            emit_status(self._log_manager, "audio", "На паузі", "warn")
            emit_status(self._log_manager, "whisper", "На паузі", "warn")
            emit_log(self._log_manager, "INFO", "Система", "Прослуховування та розпізнавання призупинено.")
        else:
            emit_status(self._log_manager, "audio", "Слухає динаміки", "ok")
            emit_status(self._log_manager, "whisper", "Очікує мовлення", "ok")
            emit_log(self._log_manager, "INFO", "Система", "Прослуховування та розпізнавання відновлено.")

    @staticmethod
    def _drain_queue(q: Any) -> list[Any]:
        items: list[Any] = []
        if q is None:
            return items
        while True:
            try:
                items.append(q.get_nowait())
            except queue.Empty:
                break
        return items

    def process_pending(self, speaker_queue: Any, mic_queue: Any = None) -> bool:
        """Process one batch from speaker/mic queues. Returns True if transcript changed."""
        pending_transcriptions: list[tuple[str, str, datetime]] = []

        mic_data: list[tuple[bytes, datetime]] = []
        if mic_queue is not None and MIC_SPEAKER_LABEL in self.audio_sources:
            for data, time_spoken in self._drain_queue(mic_queue):
                self.update_last_sample_and_phrase_status(MIC_SPEAKER_LABEL, data, time_spoken)
                mic_data.append((data, time_spoken))

        speaker_data: list[tuple[bytes, datetime]] = []
        if speaker_queue is not None and REMOTE_SPEAKER_LABEL in self.audio_sources:
            for data, time_spoken in self._drain_queue(speaker_queue):
                self.update_last_sample_and_phrase_status(REMOTE_SPEAKER_LABEL, data, time_spoken)
                speaker_data.append((data, time_spoken))

        if mic_data:
            self._process_source_batch(MIC_SPEAKER_LABEL, mic_data, pending_transcriptions)

        if speaker_data:
            self._process_source_batch(REMOTE_SPEAKER_LABEL, speaker_data, pending_transcriptions)

        if not pending_transcriptions:
            return False

        pending_transcriptions.sort(key=lambda item: item[2])
        for who_spoke, text, time_spoken in pending_transcriptions:
            self.update_transcript(who_spoke, text, time_spoken)

        self.transcript_changed_event.set()
        if self._event_bus is not None:
            self._event_bus.publish(
                TOPIC_TRANSCRIPT,
                {
                    "transcript": self.get_transcript(),
                    "chronological": self.get_chronological_transcript(),
                    "entries": [
                        {"speaker": who, "text": txt, "timestamp": ts.isoformat()}
                        for who, txt, ts in pending_transcriptions
                    ],
                },
            )
        return True

    def transcribe_audio_queue(
        self,
        speaker_queue: Any,
        mic_queue: Any = None,
        stop_event: threading.Event | None = None,
    ) -> None:
        """Continuously drain audio queues and transcribe batches until stop_event is set."""
        emit_log(self._log_manager, "INFO", "Транскрибатор", "Потік розпізнавання аудіо запущено.")

        while stop_event is None or not stop_event.is_set():
            with self._lock:
                is_paused = self.paused

            if is_paused:
                self._drain_queue(mic_queue)
                self._drain_queue(speaker_queue)
                time.sleep(0.15)
                continue

            self.process_pending(speaker_queue, mic_queue=mic_queue)
            time.sleep(0.05)

    def _process_source_batch(
        self,
        label: str,
        batch_data: list[tuple[bytes, datetime]],
        pending_transcriptions: list[tuple[str, str, datetime]],
    ) -> None:
        source_info = self.audio_sources[label]
        path: str | None = None
        try:
            emit_status(self._log_manager, "whisper", "Розпізнавання...", "busy")
            t0 = time.time()
            if hasattr(self.audio_model, "transcribe_pcm"):
                text = self.audio_model.transcribe_pcm(
                    source_info["last_sample"],
                    source_info["sample_rate"],
                    source_info["sample_width"],
                    source_info["channels"],
                )
            else:
                fd, path = tempfile.mkstemp(suffix=".wav")
                os.close(fd)
                source_info["process_data_func"](source_info["last_sample"], path)
                text = self.audio_model.get_transcription(path)

            elapsed = time.time() - t0
            if text and text.lower() != "you":
                latest_time = max(ts for _, ts in batch_data)
                pending_transcriptions.append((label, text, latest_time))
                preview = text if len(text) <= 80 else text[:77] + "..."
                emit_log(self._log_manager, "INFO", "Whisper", f"Розпізнано ({elapsed:.2f} с): «{preview}»")
                emit_status(self._log_manager, "whisper", f"Готово ({elapsed:.1f} с)", "ok")
            else:
                emit_status(self._log_manager, "whisper", "Очікує мовлення", "ok")
        except Exception as exc:
            emit_log(self._log_manager, "ERROR", "Транскрибатор", f"Помилка обробки для «{label}»: {exc}")
            emit_status(self._log_manager, "whisper", "Помилка розпізнавання", "error")
        finally:
            if path and os.path.exists(path):
                os.unlink(path)

    def update_last_sample_and_phrase_status(
        self,
        who_spoke: str,
        data: bytes,
        time_spoken: datetime,
    ) -> None:
        source_info = self.audio_sources[who_spoke]
        max_bytes = (
            source_info["sample_rate"]
            * source_info["sample_width"]
            * source_info["channels"]
            * self.max_phrase_seconds
        )
        if (
            (
                source_info["last_spoken"]
                and time_spoken - source_info["last_spoken"] > timedelta(seconds=self.phrase_timeout)
            )
            or len(source_info["last_sample"]) >= max_bytes
        ):
            source_info["last_sample"] = bytes()
            source_info["new_phrase"] = True
        else:
            source_info["new_phrase"] = False

        source_info["last_sample"] += data
        source_info["last_spoken"] = time_spoken

    def process_mic_data(self, data: bytes, temp_file_name: str) -> None:
        import custom_speech_recognition as sr

        audio_data = sr.AudioData(
            data,
            self.audio_sources[MIC_SPEAKER_LABEL]["sample_rate"],
            self.audio_sources[MIC_SPEAKER_LABEL]["sample_width"],
        )
        wav_data = io.BytesIO(audio_data.get_wav_data())
        with open(temp_file_name, "wb") as f:
            f.write(wav_data.read())

    def process_speaker_data(self, data: bytes, temp_file_name: str) -> None:
        source_info = self.audio_sources[REMOTE_SPEAKER_LABEL]
        with wave.open(temp_file_name, "wb") as wf:
            wf.setnchannels(source_info["channels"])
            wf.setsampwidth(source_info["sample_width"])
            wf.setframerate(source_info["sample_rate"])
            wf.writeframes(data)

    def update_transcript(self, who_spoke: str, text: str, time_spoken: datetime) -> None:
        with self._lock:
            source_info = self.audio_sources[who_spoke]
            transcript = self.transcript_data[who_spoke]

            if source_info["new_phrase"] or len(transcript) == 0:
                if len(transcript) >= self.max_phrases:
                    transcript.pop(-1)
                transcript.insert(0, (f"{who_spoke}: [{text}]\n\n", time_spoken))
            else:
                transcript[0] = (f"{who_spoke}: [{text}]\n\n", time_spoken)

    def _merged_transcript(self, limit: int) -> list[tuple[str, datetime]]:
        with self._lock:
            combined = list(
                merge(
                    self.transcript_data[MIC_SPEAKER_LABEL],
                    self.transcript_data[REMOTE_SPEAKER_LABEL],
                    key=lambda item: item[1],
                    reverse=True,
                )
            )
            return combined[:limit]

    def get_transcript(self) -> str:
        """Return newest-first formatted transcript."""
        return "".join(item[0] for item in self._merged_transcript(self.max_phrases))

    def get_chronological_transcript(self, max_phrases: int | None = None) -> str:
        """Return oldest-first formatted transcript for LLM context."""
        limit = self.max_phrases if max_phrases is None else max_phrases
        combined = self._merged_transcript(limit)
        combined.reverse()
        return "".join(item[0] for item in combined)

    def clear_transcript_data(self) -> None:
        with self._lock:
            self.transcript_data[MIC_SPEAKER_LABEL].clear()
            self.transcript_data[REMOTE_SPEAKER_LABEL].clear()

            for source_info in self.audio_sources.values():
                source_info["last_sample"] = bytes()
                source_info["last_spoken"] = None
                source_info["new_phrase"] = True

            self.transcript_changed_event.clear()
        emit_log(self._log_manager, "INFO", "Транскрибатор", "Контекст транскрипту очищено.")
