import collections
import logging
import threading
from datetime import datetime

MAX_LOG_ENTRIES = 1000

_LEVEL_LABELS = {
    "INFO": "ІНФО",
    "WARNING": "ПОПЕРЕДЖЕННЯ",
    "ERROR": "ПОМИЛКА",
    "DEBUG": "ДЕБАГ",
}

_lock = threading.Lock()
_log_entries = collections.deque(maxlen=MAX_LOG_ENTRIES)
_next_seq = 1

_statuses = {
    "audio": {"text": "Ініціалізація...", "kind": "busy"},
    "whisper": {"text": "Очікування...", "kind": "idle"},
    "gemini": {"text": "Очікування...", "kind": "idle"},
}

_logger = logging.getLogger("ecoute")
if not _logger.handlers:
    _logger.setLevel(logging.INFO)
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
    _logger.propagate = False


def log_event(level: str, source: str, message: str) -> None:
    global _next_seq
    level_upper = level.upper()
    level_label = _LEVEL_LABELS.get(level_upper, level_upper)
    timestamp = datetime.now().strftime("%H:%M:%S")
    formatted = f"[{timestamp}] [{level_label}] [{source}] {message}"

    with _lock:
        _log_entries.append((_next_seq, level_upper, formatted))
        _next_seq += 1

    log_method = getattr(_logger, level_upper.lower(), _logger.info)
    log_method(formatted)


def log_info(source: str, message: str) -> None:
    log_event("INFO", source, message)


def log_warn(source: str, message: str) -> None:
    log_event("WARNING", source, message)


def log_error(source: str, message: str) -> None:
    log_event("ERROR", source, message)


def get_logs_since(last_seq: int):
    with _lock:
        new_items = [entry for entry in _log_entries if entry[0] > last_seq]
        latest_seq = _log_entries[-1][0] if _log_entries else last_seq
        return new_items, latest_seq


def get_all_logs_text() -> str:
    with _lock:
        return "\n".join(entry[2] for entry in _log_entries)


def clear_logs() -> None:
    with _lock:
        _log_entries.clear()


def set_status(component: str, text: str, kind: str = "info") -> None:
    with _lock:
        _statuses[component] = {"text": text, "kind": kind}


def get_statuses():
    with _lock:
        return {k: dict(v) for k, v in _statuses.items()}
