"""Application configuration dataclass with JSON persistence and API key lookup."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
import importlib.util
import json
import os
from pathlib import Path
from typing import Any, Sequence

DEFAULT_TRANSCRIPTION_LANGUAGE = "uk"
DEFAULT_WHISPER_INITIAL_PROMPT = (
    "Технічна співбесіда виключно українською мовою. "
    "Розпізнавай мовлення українською з правильною пунктуацією."
)
DEFAULT_GEMINI_TRANSCRIBER_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_INTERVIEW_PROMPT = (
    "Транскрибуй мовлення з цього аудіо виключно українською мовою. "
    "Це запис співбесіди (інтерв'ю): якщо в мовленні трапляються іншомовні слова, "
    "технічні терміни чи назви технологій, передавай основний текст українською мовою, "
    "а загальноприйняті ІТ-терміни, назви бібліотек та команд пиши коректно. "
    "Розставляй правильну пунктуацію. "
    "Виводь лише розпізнаний текст без таймкодів, підписів спікерів чи додаткових коментарів. "
    "Якщо мовлення відсутнє або є лише шум чи тиша, не виводь нічого."
)
DEFAULT_RESPONDER_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
)
DEFAULT_INTERVIEW_SYSTEM_PROMPT = (
    "Ти — швидкий асистент для технічної співбесіди в реальному часі. "
    "Тобі передається транскрипт реплік інтерв'юера («Співрозмовник»).\n"
    "Сформуй готову, чітку та структуровану відповідь або підказку для кандидата "
    "виключно українською мовою (технічні терміни й назви технологій залишай в оригіналі).\n"
    "Правила:\n"
    "1. Відповідай насамперед на останню репліку або запитання від «Співрозмовник».\n"
    "2. Будь максимально лаконічним: пряма відповідь + 2–4 короткі тези, без води.\n"
    "3. Якщо питання неповне — дай коротку підказку за поточним контекстом."
)
DEFAULT_CHAT_SYSTEM_PROMPT = (
    "Ти — інтелектуальний AI-асистент для технічної співбесіди та навчання. "
    "Відповідай чітко, структуровано та українською мовою (технічні терміни й назви технологій залишай в оригіналі). "
    "За потреби використовуй блоки коду та LaTeX-формули ($...$ для вбудованих і $$...$$ для блокових формул). "
    "Якщо надано контекст транскрипту співбесіди, враховуй його у відповіді."
)


def load_api_key(
    attr_name: str,
    env_var: str | None = None,
    search_dirs: Sequence[Path] | None = None,
) -> str | None:
    """Load an API key from keys.py in search_dirs or fall back to environment variables."""
    if search_dirs is None:
        package_root = Path(__file__).resolve().parents[2]
        search_dirs = (Path.cwd(), package_root, package_root.parent)

    for directory in search_dirs:
        keys_path = Path(directory) / "keys.py"
        if keys_path.is_file():
            spec = importlib.util.spec_from_file_location("ecoute_keys", keys_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                value = getattr(module, attr_name, None)
                if value:
                    return str(value)

    if env_var:
        return os.environ.get(env_var)
    return None


@dataclass
class AppConfig:
    """Centralized application settings with JSON serialization."""

    transcription_mode: str = "local"
    transcription_language: str = DEFAULT_TRANSCRIPTION_LANGUAGE
    whisper_model_size: str = "small"
    whisper_initial_prompt: str = DEFAULT_WHISPER_INITIAL_PROMPT
    gemini_transcriber_model: str = DEFAULT_GEMINI_TRANSCRIBER_MODEL
    gemini_transcriber_prompt: str = DEFAULT_GEMINI_INTERVIEW_PROMPT
    gemini_responder_models: tuple[str, ...] = DEFAULT_RESPONDER_MODELS
    interview_system_prompt: str = DEFAULT_INTERVIEW_SYSTEM_PROMPT
    chat_system_prompt: str = DEFAULT_CHAT_SYSTEM_PROMPT
    include_transcript_context: bool = True
    max_chat_history: int = 20
    response_interval: float = 1.0
    auto_respond: bool = True
    max_context_phrases: int = 8
    max_phrases: int = 20
    phrase_timeout: float = 2.2
    max_phrase_seconds: int = 12
    record_timeout: float = 2.5
    energy_threshold: int = 1000
    dynamic_energy_threshold: bool = False
    pause_threshold: float = 0.5
    non_speaking_duration: float = 0.3
    mic_enabled: bool = False
    mic_device_index: int | None = None
    speaker_device_index: int | None = None
    sessions_dir: str = "sessions"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["gemini_responder_models"] = list(self.gemini_responder_models)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        valid_fields = {f.name for f in fields(cls)}
        filtered: dict[str, Any] = {}
        for key, value in data.items():
            if key not in valid_fields:
                continue
            if key == "gemini_responder_models" and isinstance(value, list):
                filtered[key] = tuple(str(item) for item in value)
            else:
                filtered[key] = value
        return cls(**filtered)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return target

    @classmethod
    def load(cls, path: str | Path) -> AppConfig:
        source = Path(path)
        if not source.is_file():
            return cls()
        raw = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return cls()
        return cls.from_dict(raw)
