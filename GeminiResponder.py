import threading
import time
from google import genai
from google.genai import types
from AppLogger import log_error, log_info, log_warn, set_status
from TranscriberModels import _load_key_from_keys_py

DEFAULT_RESPONDER_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
)

MAX_CONTEXT_PHRASES = 8

INTERVIEW_SYSTEM_PROMPT = (
    "Ти — швидкий асистент для технічної співбесіди в реальному часі. "
    "Тобі передається транскрипт реплік інтерв'юера («Співрозмовник»).\n"
    "Сформуй готову, чітку та структуровану відповідь або підказку для кандидата "
    "виключно українською мовою (технічні терміни й назви технологій залишай в оригіналі).\n"
    "Правила:\n"
    "1. Відповідай насамперед на останню репліку або запитання від «Співрозмовник».\n"
    "2. Будь максимально лаконічним: пряма відповідь + 2–4 короткі тези, без води.\n"
    "3. Якщо питання неповне — дай коротку підказку за поточним контекстом."
)


class GeminiResponder:
    def __init__(
        self,
        api_key=None,
        models=DEFAULT_RESPONDER_MODELS,
        response_interval=1.0,
    ):
        if api_key is None:
            api_key = _load_key_from_keys_py("GEMINI_API_KEY", "GEMINI_API_KEY")
        if not api_key:
            set_status("gemini", "Відсутній API-ключ", "error")
            raise ValueError("GEMINI_API_KEY не знайдено у файлі keys.py або змінних середовища.")

        # Без прихованих довгих авто-повторів SDK та з чітким дедлайном на запит
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=12000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self.models = tuple(models)
        self.active_model = self.models[0]
        self.response_interval = response_interval
        self.auto_respond = True

        self._lock = threading.Lock()
        self._response = "Очікую на репліку співрозмовника для підказки..."
        self._status = f"Готовий ({self.active_model})"
        self._last_processed_transcript = ""
        self._manual_trigger_event = threading.Event()

        set_status("gemini", f"Готовий ({self.active_model})", "ok")
        log_info("Gemini", f"Асистент ініціалізований (швидка модель: {self.models[0]}).")

    def get_response(self):
        with self._lock:
            return self._response

    def get_status(self):
        with self._lock:
            return self._status

    def set_auto_respond(self, enabled: bool):
        with self._lock:
            self.auto_respond = bool(enabled)
        state_text = "увімкнено" if self.auto_respond else "вимкнено"
        log_info("Gemini", f"Автоматичні відповіді {state_text}.")

    def update_response_interval(self, interval: float):
        with self._lock:
            self.response_interval = max(0.0, float(interval))

    def clear_response(self):
        with self._lock:
            self._response = "Очікую на репліку співрозмовника для підказки..."
            self._status = f"Очищено ({self.active_model})"
            self._last_processed_transcript = ""
        set_status("gemini", f"Готовий ({self.active_model})", "ok")
        log_info("Gemini", "Відповідь та історію запитів очищено.")

    def request_manual_response(self):
        log_info("Gemini", "Запит на миттєву генерацію відповіді.")
        self._manual_trigger_event.set()

    def _build_config(self, model_name: str):
        if "2.5" in model_name:
            thinking_config = types.ThinkingConfig(thinking_budget=0)
        elif "lite" in model_name or "3.6" in model_name:
            thinking_config = types.ThinkingConfig(thinking_level=types.ThinkingLevel.MINIMAL)
        else:
            thinking_config = types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW)

        return types.GenerateContentConfig(
            system_instruction=INTERVIEW_SYSTEM_PROMPT,
            temperature=0.2,
            max_output_tokens=450,
            thinking_config=thinking_config,
        )

    def generate_response(self, transcript: str, on_chunk=None):
        prompt = (
            "Транскрипт співрозмовника (від давніших реплік до найновіших):\n\n"
            f"{transcript}\n\n"
            "Коротка відповідь-підказка:"
        )

        last_error = None
        for model_name in self.models:
            try:
                t0 = time.time()
                log_info("Gemini", f"Потоковий запит до {model_name}...")
                parts = []
                first_chunk_time = None
                for chunk in self.client.models.generate_content_stream(
                    model=model_name,
                    contents=prompt,
                    config=self._build_config(model_name),
                ):
                    if chunk.text:
                        if first_chunk_time is None:
                            first_chunk_time = time.time() - t0
                            set_status("gemini", f"Пише {model_name} ({first_chunk_time:.1f} с)...", "busy")
                        parts.append(chunk.text)
                        if on_chunk is not None:
                            on_chunk("".join(parts).strip(), model_name, first_chunk_time)

                text = "".join(parts).strip()
                if text:
                    self.active_model = model_name
                    return text, model_name, first_chunk_time or (time.time() - t0)
            except Exception as e:
                last_error = e
                err_str = str(e)
                if any(
                    code in err_str
                    for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "404", "NOT_FOUND", "timed out", "Timeout")
                ):
                    log_warn("Gemini", f"Модель {model_name} не відповіла вчасно ({err_str[:100]}), перемикаюсь на наступну...")
                    continue
                raise

        raise RuntimeError(f"Усі моделі Gemini тимчасово недоступні: {last_error}")

    def respond_to_transcriber(self, transcriber):
        log_info("Gemini", "Фоновий потік асистента запущено.")
        while True:
            manual = self._manual_trigger_event.is_set()
            changed = transcriber.transcript_changed_event.is_set()

            if not manual and not changed:
                transcriber.transcript_changed_event.wait(timeout=0.15)
                if not self._manual_trigger_event.is_set() and not transcriber.transcript_changed_event.is_set():
                    continue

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

            transcript = transcriber.get_chronological_transcript(max_phrases=MAX_CONTEXT_PHRASES).strip()
            if not transcript:
                if manual:
                    log_warn("Gemini", "Транскрипт порожній — нічого аналізувати.")
                continue

            with self._lock:
                if not manual and transcript == self._last_processed_transcript:
                    continue
                self._status = "Звертаюсь до Gemini..."

            set_status("gemini", "З'єднання...", "busy")

            def _on_stream_chunk(partial_text, model_name, ttft):
                if partial_text:
                    with self._lock:
                        self._response = partial_text
                        self._status = f"{model_name} • старт {ttft:.1f} с..."

            try:
                start_time = time.time()
                answer, used_model, ttft = self.generate_response(transcript, on_chunk=_on_stream_chunk)
                elapsed = time.time() - start_time
                with self._lock:
                    self._response = answer
                    self._last_processed_transcript = transcript
                    self._status = f"{used_model} • {ttft:.1f}/{elapsed:.1f} с"
                set_status("gemini", f"{used_model} ({elapsed:.1f} с)", "ok")
                log_info(
                    "Gemini",
                    f"Відповідь від {used_model}: 1-й токен {ttft:.2f} с, усього {elapsed:.2f} с ({len(answer)} симв.).",
                )
            except Exception as e:
                log_error("Gemini", f"Не вдалося згенерувати відповідь: {e}")
                with self._lock:
                    self._status = "Помилка запиту"
                set_status("gemini", "Помилка запиту", "error")

            if not manual and interval > 0.35:
                remaining_wait = interval - 0.35
                steps = int(remaining_wait / 0.15)
                for _ in range(steps):
                    if self._manual_trigger_event.is_set():
                        break
                    time.sleep(0.15)
