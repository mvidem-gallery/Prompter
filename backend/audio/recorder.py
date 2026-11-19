"""Background audio recorders for microphone and system speaker loopback."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.audio.devices import find_default_speaker_loopback
from backend.core.config import AppConfig
from backend.core.logging import LogManager
from backend.providers.base import emit_log, emit_status


class BaseRecorder:
    """Base background audio recorder pushing raw PCM chunks into a queue."""

    def __init__(
        self,
        source: Any,
        config: AppConfig | None = None,
        log_manager: LogManager | None = None,
        recognizer: Any = None,
    ) -> None:
        if source is None:
            raise ValueError("Джерело аудіо не може бути None")

        cfg = config or AppConfig()
        self._log_manager = log_manager
        self.record_timeout = cfg.record_timeout
        self.source = source
        self._stop_listening = None

        if recognizer is not None:
            self.recorder = recognizer
        else:
            import custom_speech_recognition as sr

            self.recorder = sr.Recognizer()

        self.recorder.energy_threshold = cfg.energy_threshold
        self.recorder.dynamic_energy_threshold = cfg.dynamic_energy_threshold
        self.recorder.pause_threshold = cfg.pause_threshold
        self.recorder.non_speaking_duration = cfg.non_speaking_duration

    def adjust_for_noise(self, device_name: str, msg: str) -> None:
        emit_log(self._log_manager, "INFO", "Аудіо", f"Калібрування фонового шуму для «{device_name}». {msg}")
        emit_status(self._log_manager, "audio", "Калібрування шуму...", "busy")
        with self.source:
            self.recorder.adjust_for_ambient_noise(self.source, duration=0.5)
        emit_log(self._log_manager, "INFO", "Аудіо", f"Калібрування шуму для «{device_name}» завершено.")

    def record_into_queue(self, audio_queue: Any) -> None:
        """Start background listening and push (raw_pcm_bytes, utc_timestamp) tuples to audio_queue."""

        def record_callback(_: Any, audio: Any) -> None:
            data = audio.get_raw_data()
            audio_queue.put((data, datetime.now(timezone.utc)))

        self._stop_listening = self.recorder.listen_in_background(
            self.source,
            record_callback,
            phrase_time_limit=self.record_timeout,
        )
        emit_log(self._log_manager, "INFO", "Аудіо", "Фоновий запис аудіопотоку запущено.")

    def stop(self) -> None:
        """Stop the background recording thread if active."""
        if self._stop_listening is not None:
            self._stop_listening(wait_for_stop=False)
            self._stop_listening = None
            emit_log(self._log_manager, "INFO", "Аудіо", "Запис аудіопотоку зупинено.")


class DefaultMicRecorder(BaseRecorder):
    """Recorder bound to the default system microphone (16 kHz)."""

    def __init__(
        self,
        config: AppConfig | None = None,
        log_manager: LogManager | None = None,
        sr_module: Any = None,
    ) -> None:
        if sr_module is None:
            import custom_speech_recognition as sr_module

        cfg = config or AppConfig()
        source = sr_module.Microphone(
            device_index=cfg.mic_device_index,
            sample_rate=16000,
        )
        super().__init__(
            source=source,
            config=cfg,
            log_manager=log_manager,
            recognizer=sr_module.Recognizer(),
        )
        self.adjust_for_noise("Мікрофон за замовчуванням", "Будь ласка, скажіть щось у мікрофон...")


class DefaultSpeakerRecorder(BaseRecorder):
    """Recorder bound to the default system speaker WASAPI loopback."""

    def __init__(
        self,
        config: AppConfig | None = None,
        log_manager: LogManager | None = None,
        pyaudio_module: Any = None,
        sr_module: Any = None,
    ) -> None:
        if pyaudio_module is None:
            import pyaudiowpatch as pyaudio_module
        if sr_module is None:
            import custom_speech_recognition as sr_module

        emit_status(log_manager, "audio", "Пошук динаміків...", "busy")
        try:
            device = find_default_speaker_loopback(pyaudio_module=pyaudio_module)
        except RuntimeError:
            emit_log(log_manager, "ERROR", "Аудіо", "Не знайдено loopback-пристрій для системних динаміків.")
            emit_status(log_manager, "audio", "Loopback не знайдено", "error")
            raise

        self.device_name = device.name
        emit_log(
            log_manager,
            "INFO",
            "Аудіо",
            f"Обрано пристрій: {device.name} ({device.sample_rate} Гц, {device.channels} кан.).",
        )

        source = sr_module.Microphone(
            speaker=True,
            device_index=device.index,
            sample_rate=device.sample_rate,
            chunk_size=pyaudio_module.get_sample_size(pyaudio_module.paInt16),
            channels=device.channels,
        )
        super().__init__(
            source=source,
            config=config,
            log_manager=log_manager,
            recognizer=sr_module.Recognizer(),
        )
        self.adjust_for_noise("Динаміки за замовчуванням", "Очікую фоновий рівень звуку...")
        emit_status(log_manager, "audio", f"Слухає ({device.sample_rate // 1000} кГц)", "ok")
