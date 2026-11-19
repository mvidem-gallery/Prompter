import importlib.util
import os
import time
import wave
from pathlib import Path
from AppLogger import log_error, log_info, set_status

TRANSCRIPTION_LANGUAGE = "uk"
DEFAULT_MODEL_MODE = "local"
FASTER_WHISPER_MODEL_SIZE = "small"
FASTER_WHISPER_INITIAL_PROMPT = (
    "Технічна співбесіда виключно українською мовою. "
    "Розпізнавай мовлення українською з правильною пунктуацією."
)
GEMINI_MODEL_NAME = "gemini-3.5-flash-lite"
GEMINI_INTERVIEW_PROMPT = (
    "Транскрибуй мовлення з цього аудіо виключно українською мовою. "
    "Це запис співбесіди (інтерв'ю): якщо в мовленні трапляються іншомовні слова, "
    "технічні терміни чи назви технологій, передавай основний текст українською мовою, "
    "а загальноприйняті ІТ-терміни, назви бібліотек та команд пиши коректно. "
    "Розставляй правильну пунктуацію. "
    "Виводь лише розпізнаний текст без таймкодів, підписів спікерів чи додаткових коментарів. "
    "Якщо мовлення відсутнє або є лише шум чи тиша, не виводь нічого."
)


def _load_key_from_keys_py(attr_name, env_var=None):
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "keys.py",
        base_dir.parent / "keys.py",
    ]
    for keys_path in candidates:
        if keys_path.is_file():
            spec = importlib.util.spec_from_file_location("ecoute_keys", keys_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                value = getattr(module, attr_name, None)
                if value:
                    return value
    if env_var:
        return os.environ.get(env_var)
    return None


def get_model(mode=DEFAULT_MODEL_MODE):
    if mode is False or mode == "local":
        return FasterWhisperTranscriber()
    if mode is True or mode == "gemini":
        return GeminiTranscriber()
    if mode == "openai":
        return APIWhisperTranscriber()
    raise ValueError(f"Невідомий режим транскрибації: {mode}")


class FasterWhisperTranscriber:
    TARGET_SAMPLE_RATE = 16000

    def __init__(
        self,
        model_size=FASTER_WHISPER_MODEL_SIZE,
        language=TRANSCRIPTION_LANGUAGE,
        initial_prompt=FASTER_WHISPER_INITIAL_PROMPT,
    ):
        import torch
        from faster_whisper import WhisperModel

        self.model_size = model_size
        self.language = language
        self.initial_prompt = initial_prompt
        use_cuda = torch.cuda.is_available()
        device = "cuda" if use_cuda else "cpu"
        compute_type = "float16" if use_cuda else "int8"
        cpu_threads = 0 if use_cuda else min(12, max(4, (os.cpu_count() or 4) - 2))

        set_status("whisper", f"Завантаження {model_size}...", "busy")
        log_info(
            "Whisper",
            f"Завантаження локальної моделі {model_size} (мова={language}, пристрій={device}, тип={compute_type}, потоки={cpu_threads})...",
        )
        t0 = time.time()
        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
        )
        elapsed = time.time() - t0
        self.runtime_label = f"{model_size} • {device.upper()} {compute_type}"
        set_status("whisper", f"Готовий ({model_size}, {device.upper()})", "ok")
        log_info("Whisper", f"Модель {model_size} завантажена за {elapsed:.1f} с (GPU: {use_cuda}).")

    def _pcm_to_float32_16k(self, raw_frames, sample_rate, sample_width, channels):
        import audioop
        import numpy as np

        if not raw_frames:
            return np.array([], dtype=np.float32)

        if sample_width == 1:
            raw_frames = audioop.bias(raw_frames, 1, -128)
            raw_frames = audioop.lin2lin(raw_frames, 1, 2)
        elif sample_width != 2:
            raw_frames = audioop.lin2lin(raw_frames, sample_width, 2)

        audio = np.frombuffer(raw_frames, dtype=np.int16)
        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1).astype(np.int16)

        if sample_rate != self.TARGET_SAMPLE_RATE and len(audio) > 0:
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

    def _load_wav_audio(self, wav_file_path):
        with wave.open(wav_file_path, "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())
        return self._pcm_to_float32_16k(raw_frames, sample_rate, sample_width, channels)

    def _transcribe_array(self, audio):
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
            condition_on_previous_text=False,
        )
        full_text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        return full_text.strip()

    def transcribe_pcm(self, raw_frames, sample_rate, sample_width, channels):
        try:
            audio = self._pcm_to_float32_16k(raw_frames, sample_rate, sample_width, channels)
            return self._transcribe_array(audio)
        except Exception as e:
            log_error("Whisper", f"Помилка локальної транскрибації: {e}")
            return ""

    def get_transcription(self, wav_file_path):
        try:
            if not os.path.exists(wav_file_path) or os.path.getsize(wav_file_path) <= 44:
                return ""
            audio = self._load_wav_audio(wav_file_path)
            return self._transcribe_array(audio)
        except Exception as e:
            log_error("Whisper", f"Помилка локальної транскрибації: {e}")
            return ""


class APIWhisperTranscriber:
    def __init__(self, api_key=None, language=TRANSCRIPTION_LANGUAGE):
        from openai import OpenAI

        if api_key is None:
            api_key = _load_key_from_keys_py("OPENAI_API_KEY", "OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key)
        self.language = language
        set_status("whisper", "Готовий (OpenAI API)", "ok")
        log_info("Whisper", "Ініціалізовано OpenAI Whisper API.")

    def get_transcription(self, wav_file_path):
        try:
            with open(wav_file_path, "rb") as audio_file:
                result = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language=self.language,
                )
            return result.text.strip()
        except Exception as e:
            log_error("Whisper", f"Помилка запиту до OpenAI Whisper: {e}")
            return ""


class GeminiTranscriber:
    def __init__(
        self,
        api_key=None,
        model_name=GEMINI_MODEL_NAME,
        prompt=GEMINI_INTERVIEW_PROMPT,
    ):
        from google import genai
        from google.genai import types

        if api_key is None:
            api_key = _load_key_from_keys_py("GEMINI_API_KEY", "GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY не знайдено у файлі keys.py або змінних середовища.")

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=12000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self.model_name = model_name
        self.prompt = prompt
        self._types = types
        set_status("whisper", f"Готовий ({self.model_name})", "ok")
        log_info("Транскрибатор", f"Ініціалізовано Gemini-транскрибатор ({self.model_name}, мова={TRANSCRIPTION_LANGUAGE}).")

    def _build_thinking_config(self):
        if "2.5" in self.model_name:
            return self._types.ThinkingConfig(thinking_budget=0)
        if "lite" in self.model_name or "3.6" in self.model_name:
            return self._types.ThinkingConfig(thinking_level=self._types.ThinkingLevel.MINIMAL)
        return self._types.ThinkingConfig(thinking_level=self._types.ThinkingLevel.LOW)

    def get_transcription(self, wav_file_path):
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
                    thinking_config=self._build_thinking_config(),
                ),
            )
            return (response.text or "").strip()
        except Exception as e:
            log_error("Транскрибатор", f"Помилка запиту до Gemini ({self.model_name}): {e}")
            return ""
