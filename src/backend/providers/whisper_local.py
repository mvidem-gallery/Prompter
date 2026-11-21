"""Local faster-whisper transcription provider."""

from __future__ import annotations

import os
import time
from typing import Any, Callable
import wave

from backend.core.config import (
    DEFAULT_TRANSCRIPTION_LANGUAGE,
    DEFAULT_WHISPER_INITIAL_PROMPT,
)
from backend.core.logging import LogManager
from backend.providers.base import emit_log, emit_status


class WhisperLocalTranscriber:
    """Local speech-to-text provider backed by faster-whisper."""

    TARGET_SAMPLE_RATE = 16000

    def __init__(
        self,
        model_size: str = "small",
        language: str = DEFAULT_TRANSCRIPTION_LANGUAGE,
        initial_prompt: str = DEFAULT_WHISPER_INITIAL_PROMPT,
        log_manager: LogManager | None = None,
        model: Any = None,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_size = model_size
        self.language = language
        self.initial_prompt = initial_prompt
        self._log_manager = log_manager

        if model is not None:
            self.model = model
            self.runtime_label = f"{model_size} • custom"
            emit_status(self._log_manager, "whisper", f"Готовий ({model_size})", "ok")
            return

        device, compute_type, cpu_threads, use_cuda = self._detect_runtime()
        emit_status(self._log_manager, "whisper", f"Завантаження {model_size}...", "busy")
        emit_log(
            self._log_manager,
            "INFO",
            "Whisper",
            f"Завантаження локальної моделі {model_size} "
            f"(мова={language}, пристрій={device}, тип={compute_type}, потоки={cpu_threads})...",
        )

        t0 = time.time()
        if model_factory is None:
            from faster_whisper import WhisperModel

            model_factory = WhisperModel

        self.model = model_factory(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
        )
        elapsed = time.time() - t0
        self.runtime_label = f"{model_size} • {device.upper()} {compute_type}"
        emit_status(self._log_manager, "whisper", f"Готовий ({model_size}, {device.upper()})", "ok")
        emit_log(
            self._log_manager,
            "INFO",
            "Whisper",
            f"Модель {model_size} завантажена за {elapsed:.1f} с (GPU: {use_cuda}).",
        )

    @staticmethod
    def _detect_runtime() -> tuple[str, str, int, bool]:
        try:
            import torch

            use_cuda = bool(torch.cuda.is_available())
        except Exception:
            use_cuda = False
        device = "cuda" if use_cuda else "cpu"
        compute_type = "float16" if use_cuda else "int8"
        cpu_threads = 0 if use_cuda else min(12, max(4, (os.cpu_count() or 4) - 2))
        return device, compute_type, cpu_threads, use_cuda

    def _pcm_to_float32_16k(
        self,
        raw_frames: bytes,
        sample_rate: int,
        sample_width: int,
        channels: int,
    ) -> Any:
        try:
            import numpy as np
        except ImportError:
            np = None

        if not raw_frames:
            return np.array([], dtype=np.float32) if np is not None else []

        if sample_width != 2:
            import audioop

            if sample_width == 1:
                raw_frames = audioop.bias(raw_frames, 1, -128)
            raw_frames = audioop.lin2lin(raw_frames, sample_width, 2)

        if np is None:
            import array

            pcm = array.array("h")
            pcm.frombytes(raw_frames)
            if channels > 1:
                mono = [
                    sum(pcm[i : i + channels]) / channels
                    for i in range(0, len(pcm), channels)
                ]
            else:
                mono = list(pcm)
            return [sample / 32768.0 for sample in mono]

        audio = np.frombuffer(raw_frames, dtype=np.int16)
        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1).astype(np.int16)

        if sample_rate != self.TARGET_SAMPLE_RATE and len(audio) > 0:
            import audioop

            resampled_bytes, _ = audioop.ratecv(
                audio.tobytes(),
                2,
                1,
                sample_rate,
                self.TARGET_SAMPLE_RATE,
                None,
            )
            audio = np.frombuffer(resampled_bytes, dtype=np.int16)

        return audio.astype(np.float32) / 32768.0

    def _load_wav_audio(self, wav_file_path: str) -> Any:
        with wave.open(wav_file_path, "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())
        return self._pcm_to_float32_16k(raw_frames, sample_rate, sample_width, channels)

    def _transcribe_array(self, audio: Any) -> str:
        if len(audio) == 0:
            return ""
        segments, _ = self.model.transcribe(
            audio,
            beam_size=1,
            best_of=1,
            language=self.language,
            task="transcribe",
            multilingual=False,
            without_timestamps=True,
            initial_prompt=self.initial_prompt,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500, "threshold": 0.5},
            condition_on_previous_text=False,
            no_speech_threshold=0.5,
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.2,
        )
        parts: list[str] = []
        for segment in segments:
            text_part = getattr(segment, "text", "").strip()
            if not text_part:
                continue
            no_speech_prob = getattr(segment, "no_speech_prob", 0.0)
            avg_logprob = getattr(segment, "avg_logprob", 0.0)
            if no_speech_prob is not None and no_speech_prob > 0.55:
                continue
            if avg_logprob is not None and avg_logprob < -1.0:
                continue
            parts.append(text_part)
        return " ".join(parts).strip()

    def transcribe_pcm(
        self,
        raw_frames: bytes,
        sample_rate: int,
        sample_width: int,
        channels: int,
    ) -> str:
        """Transcribe raw PCM frames directly without writing a temporary WAV file."""
        try:
            audio = self._pcm_to_float32_16k(raw_frames, sample_rate, sample_width, channels)
            return self._transcribe_array(audio)
        except Exception as exc:
            emit_log(self._log_manager, "ERROR", "Whisper", f"Помилка локальної транскрибації: {exc}")
            return ""

    def get_transcription(self, wav_file_path: str) -> str:
        """Transcribe speech from a WAV file path."""
        try:
            if not os.path.exists(wav_file_path) or os.path.getsize(wav_file_path) <= 44:
                return ""
            audio = self._load_wav_audio(wav_file_path)
            return self._transcribe_array(audio)
        except Exception as exc:
            emit_log(self._log_manager, "ERROR", "Whisper", f"Помилка локальної транскрибації: {exc}")
            return ""
