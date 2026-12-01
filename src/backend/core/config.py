"""Application configuration dataclass with JSON persistence and API key lookup."""

from __future__ import annotations

from datetime import datetime
from dataclasses import asdict, dataclass, field, fields
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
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
AVAILABLE_GEMINI_MODELS: tuple[str, ...] = (
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
)
AVAILABLE_GEMINI_TRANSCRIBER_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-2.5-pro",
)
DEFAULT_RESPONDER_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
)
AVAILABLE_CLAUDE_MODELS: tuple[str, ...] = (
    "claude-sonnet-4-5",
    "claude-opus-4-1",
    "claude-haiku-4-5",
)
DEFAULT_CLAUDE_RESPONDER_MODELS: tuple[str, ...] = (
    "claude-sonnet-4-5",
    "claude-opus-4-1",
    "claude-haiku-4-5",
)
AVAILABLE_RESPONDER_PROVIDERS: tuple[str, ...] = ("gemini", "claude")
WIDGET_SCALE_MIN = 0.75
WIDGET_SCALE_MAX = 1.60
DEFAULT_WIDGET_SCALES: dict[str, float] = {
    "header": 1.0,
    "toolbar": 1.0,
    "transcript": 1.0,
    "chat": 1.0,
    "composer": 1.0,
    "logs": 1.0,
}
LAYOUT_RATIO_BOUNDS: dict[str, tuple[float, float]] = {
    "transcript_ratio": (0.15, 0.75),
    "composer_height": (60.0, 360.0),
    "log_height": (80.0, 420.0),
}
DEFAULT_LAYOUT_RATIOS: dict[str, float] = {
    "transcript_ratio": 0.38,
    "composer_height": 120.0,
    "log_height": 150.0,
}
PHRASE_OVERLAP_MIN = 0.0
PHRASE_OVERLAP_MAX = 0.75
DEFAULT_PHRASE_OVERLAP_RATIO = 0.5


def _clamp_float(value: Any, min_val: float, max_val: float, default: float) -> float:
    """Parse value as float, falling back to default on invalid/non-finite input, and clamp to [min_val, max_val]."""
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        numeric = default
    if math.isnan(numeric) or math.isinf(numeric):
        numeric = default
    return max(min_val, min(max_val, numeric))


def clamp_widget_scale(value: Any, default: float = 1.0) -> float:
    """Clamp a widget scale factor to [WIDGET_SCALE_MIN, WIDGET_SCALE_MAX]."""
    return _clamp_float(value, WIDGET_SCALE_MIN, WIDGET_SCALE_MAX, default)


def normalize_widget_scales(raw: Any) -> dict[str, float]:
    """Return a complete, clamped widget_scales mapping for all known widgets."""
    scales = dict(DEFAULT_WIDGET_SCALES)
    if isinstance(raw, dict):
        for key in DEFAULT_WIDGET_SCALES:
            if key in raw:
                scales[key] = clamp_widget_scale(raw[key], DEFAULT_WIDGET_SCALES[key])
    return scales


def clamp_layout_ratio(key: str, value: Any, default: float | None = None) -> float:
    """Clamp a layout ratio/dimension for a known key to its configured bounds."""
    if key not in LAYOUT_RATIO_BOUNDS:
        raise KeyError(f"Unknown layout ratio key: {key}")
    min_val, max_val = LAYOUT_RATIO_BOUNDS[key]
    fallback = DEFAULT_LAYOUT_RATIOS[key] if default is None else default
    return _clamp_float(value, min_val, max_val, fallback)


def normalize_layout_ratios(raw: Any) -> dict[str, float]:
    """Return a complete, clamped layout_ratios mapping for all known layout keys."""
    ratios = dict(DEFAULT_LAYOUT_RATIOS)
    if isinstance(raw, dict):
        for key in DEFAULT_LAYOUT_RATIOS:
            if key in raw:
                ratios[key] = clamp_layout_ratio(key, raw[key], DEFAULT_LAYOUT_RATIOS[key])
    return ratios


def clamp_phrase_overlap_ratio(value: Any, default: float = DEFAULT_PHRASE_OVERLAP_RATIO) -> float:
    """Clamp phrase_overlap_ratio to [PHRASE_OVERLAP_MIN, PHRASE_OVERLAP_MAX]."""
    return _clamp_float(value, PHRASE_OVERLAP_MIN, PHRASE_OVERLAP_MAX, default)


def normalize_ui_theme(value: Any) -> str:
    """Return "light" or "dark"; anything else falls back to "dark"."""
    text = value.strip().lower() if isinstance(value, str) else ""
    return text if text in ("dark", "light") else "dark"


def normalize_responder_provider(value: Any, default: str = "gemini") -> str:
    """Normalize responder_provider to a supported provider ('gemini' or 'claude')."""
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned in AVAILABLE_RESPONDER_PROVIDERS:
            return cleaned
    return default


def normalize_model_tuple(raw: Any, default: tuple[str, ...]) -> tuple[str, ...]:
    """Normalize a sequence of model names to a non-empty tuple of stripped strings."""
    if isinstance(raw, (list, tuple)):
        cleaned = tuple(str(item).strip() for item in raw if str(item).strip())
        if cleaned:
            return cleaned
    return default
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
DEFAULT_STUDENT_INTERVIEW_PROMPT = (
    "Ти — швидкий навчальний асистент для лекцій, семінарів і занять у реальному часі. "
    "Тобі передається транскрипт мовлення викладача або обговорення («Співрозмовник»).\n"
    "Сформуй чітке, зрозуміле пояснення або розв'язок виключно українською мовою "
    "(наукові терміни, формули та назви інструментів залишай коректними, за потреби з LaTeX $...$ / $$...$$).\n"
    "Правила:\n"
    "1. Відповідай насамперед на останнє запитання, тезу або задачу викладача.\n"
    "2. Пояснюй покроково: коротке визначення або суть, ключові формули/алгоритм та лаконічний приклад.\n"
    "3. Якщо питання неповне або це фрагмент лекції — узагальни головну думку й підкажи, що варто уточнити."
)
DEFAULT_STUDENT_CHAT_PROMPT = (
    "Ти — інтелектуальний навчальний AI-асистент для студентів (лекції, лабораторні, домашні завдання, підготовка до іспитів). "
    "Відповідай структуровано, покроково та українською мовою (наукові терміни й назви технологій залишай точними).\n"
    "Правила форматування та пояснення:\n"
    "1. Давай чіткі визначення понять і логічний хід міркувань крок за кроком.\n"
    "2. Для академічних задач наводь повний розв'язок із проміжними викладками та перевіркою результату.\n"
    "3. Використовуй LaTeX-формули ($...$ для вбудованих і $$...$$ для блокових) та блоки коду з коментарями.\n"
    "4. Якщо надано контекст транскрипту лекції чи заняття, спирайся на нього у відповіді."
)
DEFAULT_PROMPT_PROFILE_ID = "technical-interview"
BUILTIN_PROMPT_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "id": "technical-interview",
        "name": "Технічна співбесіда",
        "description": "Лаконічні та структуровані підказки й відповіді для проходження технічних інтерв'ю.",
        "interview_system_prompt": DEFAULT_INTERVIEW_SYSTEM_PROMPT,
        "chat_system_prompt": DEFAULT_CHAT_SYSTEM_PROMPT,
        "is_builtin": True,
    },
    {
        "id": "student",
        "name": "Студент / Навчання",
        "description": "Покрокові пояснення, визначення, розв'язання задач та конспектування лекцій і занять.",
        "interview_system_prompt": DEFAULT_STUDENT_INTERVIEW_PROMPT,
        "chat_system_prompt": DEFAULT_STUDENT_CHAT_PROMPT,
        "is_builtin": True,
    },
)
_BUILTIN_PROMPT_PROFILES_BY_ID: dict[str, dict[str, Any]] = {
    profile["id"]: profile for profile in BUILTIN_PROMPT_PROFILES
}


def _default_prompt_profiles() -> list[dict[str, Any]]:
    """Return fresh copies of all built-in prompt profiles."""
    return [dict(profile) for profile in BUILTIN_PROMPT_PROFILES]


def normalize_prompt_profiles(raw: Any) -> list[dict[str, Any]]:
    """Normalize prompt profiles, guaranteeing built-in profiles and preserving user/custom entries."""
    by_id: dict[str, dict[str, Any]] = {
        profile["id"]: dict(profile) for profile in BUILTIN_PROMPT_PROFILES
    }
    custom_order: list[str] = []

    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            profile_id = str(item.get("id", "")).strip()
            if not profile_id:
                continue

            builtin_default = _BUILTIN_PROMPT_PROFILES_BY_ID.get(profile_id)
            if builtin_default is not None:
                name = str(item.get("name", "")).strip() or builtin_default["name"]
                description = (
                    str(item["description"])
                    if "description" in item and item["description"] is not None
                    else builtin_default["description"]
                )
                interview_prompt = (
                    str(item["interview_system_prompt"])
                    if "interview_system_prompt" in item and item["interview_system_prompt"] is not None
                    else builtin_default["interview_system_prompt"]
                )
                chat_prompt = (
                    str(item["chat_system_prompt"])
                    if "chat_system_prompt" in item and item["chat_system_prompt"] is not None
                    else builtin_default["chat_system_prompt"]
                )
                by_id[profile_id] = {
                    "id": profile_id,
                    "name": name,
                    "description": description,
                    "interview_system_prompt": interview_prompt,
                    "chat_system_prompt": chat_prompt,
                    "is_builtin": True,
                }
            else:
                name = str(item.get("name", "")).strip() or profile_id
                description = (
                    str(item["description"])
                    if "description" in item and item["description"] is not None
                    else ""
                )
                interview_prompt = (
                    str(item["interview_system_prompt"])
                    if "interview_system_prompt" in item and item["interview_system_prompt"] is not None
                    else DEFAULT_INTERVIEW_SYSTEM_PROMPT
                )
                chat_prompt = (
                    str(item["chat_system_prompt"])
                    if "chat_system_prompt" in item and item["chat_system_prompt"] is not None
                    else DEFAULT_CHAT_SYSTEM_PROMPT
                )
                if profile_id not in by_id:
                    custom_order.append(profile_id)
                by_id[profile_id] = {
                    "id": profile_id,
                    "name": name,
                    "description": description,
                    "interview_system_prompt": interview_prompt,
                    "chat_system_prompt": chat_prompt,
                    "is_builtin": False,
                }

    ordered: list[dict[str, Any]] = [
        by_id[profile["id"]] for profile in BUILTIN_PROMPT_PROFILES
    ]
    for custom_id in custom_order:
        ordered.append(by_id[custom_id])
    return ordered


def get_runtime_base_dir() -> Path:
    """Return the executable directory when frozen with PyInstaller, else current working directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def load_api_key(
    attr_name: str,
    env_var: str | None = None,
    search_dirs: Sequence[Path] | None = None,
) -> str | None:
    """Load an API key from keys.py in search_dirs or fall back to environment variables."""
    if search_dirs is None:
        package_root = Path(__file__).resolve().parents[2]
        dirs: list[Path] = []
        if getattr(sys, "frozen", False):
            dirs.append(Path(sys.executable).resolve().parent)
        dirs.append(package_root.parent)
        search_dirs = tuple(dict.fromkeys(dirs))

    for directory in search_dirs:
        keys_path = Path(directory) / "keys.py"
        if keys_path.is_file():
            spec = importlib.util.spec_from_file_location("prompter_keys", keys_path)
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
    remote_whisper_url: str = "http://127.0.0.1:8766"
    remote_whisper_model: str = "large-v3-turbo"
    remote_whisper_api_key: str = ""
    remote_ssh_enabled: bool = False
    remote_ssh_host: str = ""
    remote_ssh_port: int = 22
    remote_ssh_local_port: int = 8766
    remote_ssh_remote_port: int = 8766
    remote_ssh_start_command: str = ""
    remote_ssh_dir: str = ""
    gemini_transcriber_model: str = DEFAULT_GEMINI_TRANSCRIBER_MODEL
    gemini_transcriber_prompt: str = DEFAULT_GEMINI_INTERVIEW_PROMPT
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    responder_provider: str = "gemini"
    gemini_responder_models: tuple[str, ...] = DEFAULT_RESPONDER_MODELS
    claude_responder_models: tuple[str, ...] = DEFAULT_CLAUDE_RESPONDER_MODELS
    active_responder_model: str | None = None
    active_prompt_profile_id: str = DEFAULT_PROMPT_PROFILE_ID
    prompt_profiles: list[dict[str, Any]] = field(default_factory=_default_prompt_profiles)
    interview_system_prompt: str = DEFAULT_INTERVIEW_SYSTEM_PROMPT
    chat_system_prompt: str = DEFAULT_CHAT_SYSTEM_PROMPT
    include_transcript_context: bool = True
    max_chat_history: int = 20
    widget_scales: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WIDGET_SCALES))
    layout_ratios: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_LAYOUT_RATIOS))
    response_interval: float = 1.0
    auto_respond: bool = False
    max_context_phrases: int = 8
    max_phrases: int = 20
    phrase_timeout: float = 2.2
    max_phrase_seconds: int = 12
    phrase_overlap_ratio: float = DEFAULT_PHRASE_OVERLAP_RATIO
    record_timeout: float = 2.5
    energy_threshold: int = 1000
    dynamic_energy_threshold: bool = False
    pause_threshold: float = 0.5
    non_speaking_duration: float = 0.3
    mic_enabled: bool = False
    mic_device_index: int | None = None
    speaker_device_index: int | None = None
    sessions_dir: str = "sessions"
    ui_theme: str = "dark"

    def __post_init__(self) -> None:
        self.ui_theme = normalize_ui_theme(self.ui_theme)
        self.gemini_api_key = str(self.gemini_api_key or "").strip()
        self.openai_api_key = str(self.openai_api_key or "").strip()
        self.anthropic_api_key = str(self.anthropic_api_key or "").strip()
        self.responder_provider = normalize_responder_provider(self.responder_provider)
        self.gemini_responder_models = normalize_model_tuple(
            self.gemini_responder_models, DEFAULT_RESPONDER_MODELS
        )
        self.claude_responder_models = normalize_model_tuple(
            self.claude_responder_models, DEFAULT_CLAUDE_RESPONDER_MODELS
        )
        if isinstance(self.active_responder_model, str):
            stripped = self.active_responder_model.strip()
            self.active_responder_model = stripped if stripped else None
        elif self.active_responder_model is not None:
            self.active_responder_model = str(self.active_responder_model).strip() or None
        self.widget_scales = normalize_widget_scales(self.widget_scales)
        self.layout_ratios = normalize_layout_ratios(self.layout_ratios)
        self.phrase_overlap_ratio = clamp_phrase_overlap_ratio(self.phrase_overlap_ratio)
        self.prompt_profiles = normalize_prompt_profiles(self.prompt_profiles)
        clean_profile_id = str(self.active_prompt_profile_id or "").strip()
        valid_ids = {profile["id"] for profile in self.prompt_profiles}
        self.active_prompt_profile_id = (
            clean_profile_id if clean_profile_id in valid_ids else DEFAULT_PROMPT_PROFILE_ID
        )

    def get_prompt_profile(self, profile_id: str | None = None) -> dict[str, Any] | None:
        """Return the prompt profile dict matching profile_id (or active_prompt_profile_id)."""
        target_id = (profile_id if profile_id is not None else self.active_prompt_profile_id).strip()
        for profile in self.prompt_profiles:
            if profile.get("id") == target_id:
                return profile
        return None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["responder_provider"] = normalize_responder_provider(self.responder_provider)
        data["gemini_responder_models"] = list(self.gemini_responder_models)
        data["claude_responder_models"] = list(self.claude_responder_models)
        data["widget_scales"] = normalize_widget_scales(self.widget_scales)
        data["layout_ratios"] = normalize_layout_ratios(self.layout_ratios)
        data["phrase_overlap_ratio"] = clamp_phrase_overlap_ratio(self.phrase_overlap_ratio)
        data["prompt_profiles"] = normalize_prompt_profiles(self.prompt_profiles)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        valid_fields = {f.name for f in fields(cls)}
        filtered: dict[str, Any] = {}
        for key, value in data.items():
            if key not in valid_fields:
                continue
            if key in ("gemini_api_key", "openai_api_key", "anthropic_api_key"):
                filtered[key] = str(value or "").strip()
            elif key == "ui_theme":
                filtered[key] = normalize_ui_theme(value)
            elif key == "responder_provider":
                filtered[key] = normalize_responder_provider(value)
            elif key == "gemini_responder_models":
                filtered[key] = normalize_model_tuple(value, DEFAULT_RESPONDER_MODELS)
            elif key == "claude_responder_models":
                filtered[key] = normalize_model_tuple(value, DEFAULT_CLAUDE_RESPONDER_MODELS)
            elif key == "widget_scales":
                filtered[key] = normalize_widget_scales(value)
            elif key == "layout_ratios":
                filtered[key] = normalize_layout_ratios(value)
            elif key == "phrase_overlap_ratio":
                filtered[key] = clamp_phrase_overlap_ratio(value)
            elif key == "prompt_profiles":
                filtered[key] = normalize_prompt_profiles(value)
            elif key == "active_prompt_profile_id":
                filtered[key] = str(value).strip() if value is not None else DEFAULT_PROMPT_PROFILE_ID
            elif key == "active_responder_model":
                if isinstance(value, str):
                    filtered[key] = value.strip() or None
                elif value is None:
                    filtered[key] = None
                else:
                    filtered[key] = str(value).strip() or None
            else:
                filtered[key] = value
        return cls(**filtered)

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp_name, target)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return target

    @classmethod
    def load(cls, path: str | Path) -> AppConfig:
        source = Path(path)
        if not source.is_file():
            return cls()
        try:
            raw = json.loads(source.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            try:
                source.replace(source.with_name(f"{source.name}.corrupt-{stamp}"))
            except OSError:
                pass
            return cls()
        if not isinstance(raw, dict):
            return cls()
        return cls.from_dict(raw)
