"""Application controller bridging modular backend services and UI components."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import queue
import re
import threading
from typing import Any, Callable, Sequence

import customtkinter as ctk

from backend.audio.devices import list_loopback_devices
from backend.audio.recorder import DefaultMicRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import AudioTranscriber, MIC_SPEAKER_LABEL
from backend.core.config import AppConfig, DEFAULT_RESPONDER_MODELS
from backend.core.events import (
    AppEvent,
    EventBus,
    TOPIC_LOG,
    TOPIC_RESPONSE,
    TOPIC_STATUS,
    TOPIC_TRANSCRIPT,
)
from backend.core.logging import LogManager
from backend.providers import GeminiResponder, create_transcriber
from backend.session.exporter import export_session
from backend.session.store import SessionStore
from ui.components import (
    ActionToolbar,
    HeaderBar,
    LogDrawer,
    ResponsePane,
    SettingsData,
    SettingsModal,
    TranscriptPane,
)
from ui.theme import (
    APPEARANCE_MODE,
    COLOR_THEME,
    SPACING,
    WINDOW_MIN_SIZE,
    WINDOW_SIZE,
    WINDOW_TITLE,
)

DEFAULT_CONFIG_PATH = Path("config.json")
_DEVICE_INDEX_RE = re.compile(r"^\[(\d+)\]\s+")


class EcouteApp:
    """Main application controller wiring EventBus, audio/AI pipeline, and UI widgets."""

    def __init__(
        self,
        root: ctk.CTk,
        mode: str | None = None,
        config: AppConfig | None = None,
        config_path: str | Path = DEFAULT_CONFIG_PATH,
        event_bus: EventBus | None = None,
        log_manager: LogManager | None = None,
        session_store: SessionStore | None = None,
        auto_start: bool = True,
    ) -> None:
        self.root = root
        self.config_path = Path(config_path)
        self.config = config if config is not None else AppConfig.load(self.config_path)
        if mode is not None:
            self.config.transcription_mode = mode
        self.mode = self.config.transcription_mode

        self.event_bus = event_bus or EventBus()
        self.log_manager = log_manager or LogManager(event_bus=self.event_bus)
        self.session_store = session_store or SessionStore(event_bus=self.event_bus)

        self.speaker_queue: queue.Queue[Any] = queue.Queue()
        self.mic_queue: queue.Queue[Any] = queue.Queue()
        self.speaker_recorder: DefaultSpeakerRecorder | None = None
        self.mic_recorder: DefaultMicRecorder | None = None
        self.transcriber: AudioTranscriber | None = None
        self.responder: GeminiResponder | None = None

        self.paused = False
        self.pipeline_ready = False
        self._stop_event = threading.Event()
        self._event_queue: queue.Queue[AppEvent] = queue.Queue()
        self._unsubscribers: list[Callable[[], None]] = []
        self._statuses: dict[str, dict[str, str]] = self.log_manager.get_statuses()
        self._copy_reset_after_id: Any = None
        self._refresh_after_id: Any = None
        self._settings_modal: SettingsModal | None = None

        self._subscribe_events()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.log_manager.log_info(
            "Система",
            f"Запуск Ecoute (режим розпізнавання: {self.config.transcription_mode}).",
        )
        if auto_start:
            threading.Thread(target=self._initialize_pipeline, daemon=True).start()
        self._schedule_ui_refresh()

    def _subscribe_events(self) -> None:
        for topic in (TOPIC_LOG, TOPIC_STATUS, TOPIC_TRANSCRIPT, TOPIC_RESPONSE):
            unsub = self.event_bus.subscribe(topic, self._event_queue.put)
            self._unsubscribers.append(unsub)

    def _build_ui(self) -> None:
        ctk.set_appearance_mode(APPEARANCE_MODE)
        ctk.set_default_color_theme(COLOR_THEME)
        self.root.title(WINDOW_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(*WINDOW_MIN_SIZE)

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=0)
        self.root.grid_rowconfigure(1, weight=0)
        self.root.grid_rowconfigure(2, weight=1)
        self.root.grid_rowconfigure(3, weight=0)

        self.header_bar = HeaderBar(
            self.root,
            on_settings_click=self.open_settings,
        )
        self.header_bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(SPACING["xl"], SPACING["sm"]),
        )
        self.header_bar.update_statuses(self._statuses)

        self.toolbar = ActionToolbar(
            self.root,
            auto_respond=self.config.auto_respond,
            response_interval=int(round(self.config.response_interval)),
            mic_enabled=self.config.mic_enabled,
            on_toggle_pause=self.toggle_pause,
            on_manual_respond=self.request_manual_response,
            on_copy_response=self.copy_response,
            on_clear_context=self.clear_context,
            on_auto_toggle=self.on_auto_toggle,
            on_interval_change=self.on_interval_change,
            on_toggle_logs=self.toggle_logs,
            on_export=self.open_export_dialog,
            on_mic_toggle=self.on_mic_toggle,
        )
        self.toolbar.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["md"]),
        )

        workspace = ctk.CTkFrame(self.root, fg_color="transparent")
        workspace.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["lg"]),
        )
        workspace.grid_columnconfigure(0, weight=4)
        workspace.grid_columnconfigure(1, weight=6)
        workspace.grid_rowconfigure(0, weight=1)

        self.transcript_pane = TranscriptPane(
            workspace,
            on_copy=self._copy_text_to_clipboard,
        )
        self.transcript_pane.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))

        self.response_pane = ResponsePane(workspace)
        self.response_pane.grid(row=0, column=1, sticky="nsew", padx=(SPACING["sm"], 0))

        self.log_drawer = LogDrawer(
            self.root,
            on_copy_logs=self.copy_logs,
            on_clear_logs=self.clear_log_view,
            initially_visible=False,
        )
        self.log_drawer.grid(
            row=3,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["xl"]),
        )

    def _initialize_pipeline(self) -> None:
        try:
            self._stop_event.clear()
            speaker_recorder = DefaultSpeakerRecorder(
                config=self.config,
                log_manager=self.log_manager,
            )
            speaker_recorder.record_into_queue(self.speaker_queue)
            self.speaker_recorder = speaker_recorder

            mic_source = None
            if self.config.mic_enabled:
                mic_recorder = DefaultMicRecorder(
                    config=self.config,
                    log_manager=self.log_manager,
                )
                mic_recorder.record_into_queue(self.mic_queue)
                self.mic_recorder = mic_recorder
                mic_source = mic_recorder.source

            model = create_transcriber(
                mode=self.config.transcription_mode,
                config=self.config,
                log_manager=self.log_manager,
            )
            transcriber = AudioTranscriber(
                mic_source=mic_source,
                speaker_source=speaker_recorder.source,
                model=model,
                config=self.config,
                log_manager=self.log_manager,
                event_bus=self.event_bus,
            )
            self.transcriber = transcriber

            self.log_manager.set_status("gemini", "Підключення...", "busy")
            responder = GeminiResponder(
                models=self.config.gemini_responder_models,
                response_interval=self.config.response_interval,
                system_prompt=self.config.interview_system_prompt,
                log_manager=self.log_manager,
                event_bus=self.event_bus,
            )
            responder.set_auto_respond(self.config.auto_respond)
            self.responder = responder

            threading.Thread(
                target=transcriber.transcribe_audio_queue,
                args=(self.speaker_queue,),
                kwargs={"mic_queue": self.mic_queue, "stop_event": self._stop_event},
                daemon=True,
            ).start()

            threading.Thread(
                target=responder.respond_to_transcriber,
                args=(transcriber,),
                kwargs={"stop_event": self._stop_event},
                daemon=True,
            ).start()

            self.log_manager.log_info("Система", "Усі модулі готові до роботи.")
            self.root.after(0, self._on_pipeline_ready)
        except Exception as exc:
            self.log_manager.log_error("Система", f"Критична помилка ініціалізації: {exc}")
            self.log_manager.set_status("whisper", "Помилка запуску", "error")

    def _on_pipeline_ready(self) -> None:
        self.pipeline_ready = True
        self.toolbar.set_pipeline_ready(True)
        if self.transcriber is not None and not self.transcriber.get_transcript():
            self.transcript_pane.clear()
        if self.responder is not None:
            self.response_pane.set_status(self.responder.get_status())

    def _schedule_ui_refresh(self) -> None:
        self.process_pending_events()
        self._refresh_after_id = self.root.after(50, self._schedule_ui_refresh)

    def process_pending_events(self) -> int:
        """Drain queued EventBus events on the UI thread and update components."""
        processed = 0
        new_logs: list[tuple[int, str, str]] = []

        while True:
            try:
                event = self._event_queue.get_nowait()
            except queue.Empty:
                break

            processed += 1
            payload = event.payload

            if event.topic == TOPIC_LOG:
                new_logs.append(
                    (
                        int(payload.get("seq", 0)),
                        str(payload.get("level", "INFO")),
                        str(payload.get("formatted", "")),
                    )
                )
            elif event.topic == TOPIC_STATUS:
                component = str(payload.get("component", ""))
                if component:
                    self._statuses[component] = {
                        "text": str(payload.get("text", "—")),
                        "kind": str(payload.get("kind", "idle")),
                    }
                    self.header_bar.update_statuses(self._statuses)
            elif event.topic == TOPIC_TRANSCRIPT:
                transcript_text = str(payload.get("transcript", ""))
                self.transcript_pane.set_text(
                    transcript_text or "Очікую мовлення співрозмовника..."
                )
                for entry in payload.get("entries", ()):
                    speaker = str(entry.get("speaker", ""))
                    text = str(entry.get("text", ""))
                    ts_raw = entry.get("timestamp")
                    ts = datetime.fromisoformat(ts_raw) if isinstance(ts_raw, str) and ts_raw else None
                    if speaker and text:
                        self.session_store.add_transcript(speaker, text, timestamp=ts)
            elif event.topic == TOPIC_RESPONSE:
                text = str(payload.get("text", ""))
                model_name = str(payload.get("model_name", ""))
                is_final = bool(payload.get("is_final", False))
                cleared = bool(payload.get("cleared", False))
                ttft = float(payload.get("ttft_seconds", 0.0))
                elapsed = float(payload.get("elapsed_seconds", 0.0))

                if text:
                    self.response_pane.set_text(text)
                if cleared:
                    self.response_pane.set_status(f"Очищено ({model_name})" if model_name else "Очищено")
                elif is_final:
                    self.response_pane.set_status(f"{model_name} • {ttft:.1f}/{elapsed:.1f} с")
                    if text:
                        self.session_store.add_response(
                            text=text,
                            model_name=model_name,
                            ttft_seconds=ttft,
                            elapsed_seconds=elapsed,
                        )
                elif model_name:
                    self.response_pane.set_status(f"{model_name} • старт {ttft:.1f} с...")

        if new_logs:
            total, errors = self.log_drawer.append_logs(new_logs)
            self.toolbar.update_logs_button(
                visible=self.log_drawer.is_visible,
                total_count=total,
                error_count=errors,
            )

        return processed

    def toggle_pause(self) -> None:
        if self.transcriber is None:
            return
        self.paused = not self.paused
        self.transcriber.set_paused(self.paused)
        self.toolbar.set_paused(self.paused)

    def request_manual_response(self) -> None:
        if self.responder is not None:
            self.responder.request_manual_response()

    def clear_context(self) -> None:
        if self.transcriber is not None:
            self.transcriber.clear_transcript_data()
        if self.responder is not None:
            self.responder.clear_response()
        self._drain_queue(self.speaker_queue)
        self._drain_queue(self.mic_queue)
        self.transcript_pane.clear()
        self.response_pane.clear()

    def on_auto_toggle(self, enabled: bool | None = None) -> None:
        state = bool(self.toolbar.auto_respond_var.get()) if enabled is None else bool(enabled)
        self.config.auto_respond = state
        if self.responder is not None:
            self.responder.set_auto_respond(state)

    def on_interval_change(self, value: float | int) -> None:
        seconds = max(0, min(5, int(round(value))))
        self.config.response_interval = float(seconds)
        if self.responder is not None:
            self.responder.update_response_interval(seconds)

    def on_mic_toggle(self, enabled: bool | None = None) -> None:
        state = bool(self.toolbar.mic_enabled_var.get()) if enabled is None else bool(enabled)
        self.config.mic_enabled = state
        if state:
            if self.mic_recorder is None:
                try:
                    mic_recorder = DefaultMicRecorder(
                        config=self.config,
                        log_manager=self.log_manager,
                    )
                    mic_recorder.record_into_queue(self.mic_queue)
                    self.mic_recorder = mic_recorder
                    if self.transcriber is not None and MIC_SPEAKER_LABEL not in self.transcriber.audio_sources:
                        self.transcriber.audio_sources[MIC_SPEAKER_LABEL] = {
                            "sample_rate": mic_recorder.source.SAMPLE_RATE,
                            "sample_width": mic_recorder.source.SAMPLE_WIDTH,
                            "channels": mic_recorder.source.channels,
                            "last_sample": bytes(),
                            "last_spoken": None,
                            "new_phrase": True,
                            "process_data_func": self.transcriber.process_mic_data,
                        }
                except Exception as exc:
                    self.log_manager.log_error("Аудіо", f"Не вдалося увімкнути мікрофон: {exc}")
                    self.config.mic_enabled = False
                    self.toolbar.set_mic_enabled(False)
                    return
            self.log_manager.log_info("Аудіо", "Мікрофон увімкнено.")
        else:
            if self.mic_recorder is not None:
                self.mic_recorder.stop()
                self.mic_recorder = None
            self._drain_queue(self.mic_queue)
            self.log_manager.log_info("Аудіо", "Мікрофон вимкнено.")

    def toggle_logs(self) -> None:
        visible = self.log_drawer.toggle()
        self.toolbar.update_logs_button(
            visible=visible,
            total_count=self.log_drawer.total_count,
            error_count=self.log_drawer.error_count,
        )

    def copy_response(self) -> None:
        text = self.response_pane.get_text()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.toolbar.set_copy_feedback(True)
            if self._copy_reset_after_id is not None:
                self.root.after_cancel(self._copy_reset_after_id)
            self._copy_reset_after_id = self.root.after(
                1500,
                lambda: self.toolbar.set_copy_feedback(False),
            )

    def _copy_text_to_clipboard(self, text: str) -> None:
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.log_manager.log_info("UI", "Транскрипт скопійовано до буфера обміну.")

    def copy_logs(self) -> None:
        text = self.log_manager.get_all_logs_text()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.log_manager.log_info("UI", "Логи скопійовано до буфера обміну.")

    def clear_log_view(self) -> None:
        self.log_manager.clear_logs()
        self.log_drawer.clear()
        self.toolbar.update_logs_button(
            visible=self.log_drawer.is_visible,
            total_count=0,
            error_count=0,
        )

    def _discover_audio_devices(self) -> list[str]:
        devices = ["default"]
        try:
            for dev in list_loopback_devices():
                devices.append(f"[{dev.index}] {dev.name}")
        except Exception:
            pass
        return devices

    def _config_to_settings_data(self, available_devices: Sequence[str] = ("default",)) -> SettingsData:
        audio_device = "default"
        if self.config.speaker_device_index is not None:
            prefix = f"[{self.config.speaker_device_index}] "
            for item in available_devices:
                if item.startswith(prefix):
                    audio_device = item
                    break
            else:
                audio_device = f"[{self.config.speaker_device_index}] Device {self.config.speaker_device_index}"

        primary_gemini = (
            self.config.gemini_responder_models[0]
            if self.config.gemini_responder_models
            else DEFAULT_RESPONDER_MODELS[0]
        )
        return SettingsData(
            stt_mode=self.config.transcription_mode,
            whisper_model=self.config.whisper_model_size,
            gemini_model=primary_gemini,
            audio_device=audio_device,
            language=self.config.transcription_language,
            auto_respond=self.config.auto_respond,
            response_interval=int(round(self.config.response_interval)),
            system_prompt=self.config.interview_system_prompt,
        )

    def open_settings(self) -> None:
        available_devices = self._discover_audio_devices()
        initial = self._config_to_settings_data(available_devices)
        self._settings_modal = SettingsModal(
            self.root,
            initial_settings=initial,
            available_devices=available_devices,
            on_save=self.apply_settings,
        )

    def apply_settings(self, data: SettingsData) -> None:
        """Apply updated SettingsData to AppConfig, active pipeline, and persist to disk."""
        pipeline_changed = (
            data.stt_mode != self.config.transcription_mode
            or data.whisper_model != self.config.whisper_model_size
            or data.language != self.config.transcription_language
        )

        self.config.transcription_mode = data.stt_mode
        self.config.whisper_model_size = data.whisper_model
        self.config.transcription_language = data.language
        self.config.auto_respond = data.auto_respond
        self.config.response_interval = float(data.response_interval)
        if data.system_prompt:
            self.config.interview_system_prompt = data.system_prompt

        ordered_models = [data.gemini_model] + [
            m for m in DEFAULT_RESPONDER_MODELS if m != data.gemini_model
        ]
        self.config.gemini_responder_models = tuple(ordered_models)

        if data.audio_device == "default":
            new_device_idx = None
        else:
            match = _DEVICE_INDEX_RE.match(data.audio_device)
            new_device_idx = int(match.group(1)) if match else self.config.speaker_device_index
        if new_device_idx != self.config.speaker_device_index:
            self.config.speaker_device_index = new_device_idx
            pipeline_changed = True

        self.mode = self.config.transcription_mode
        self.config.save(self.config_path)

        self.toolbar.auto_respond_var.set(data.auto_respond)
        self.toolbar.set_interval(data.response_interval)

        if self.responder is not None:
            self.responder.set_auto_respond(data.auto_respond)
            self.responder.update_response_interval(data.response_interval)
            self.responder.system_prompt = self.config.interview_system_prompt
            self.responder.models = self.config.gemini_responder_models
            self.responder.active_model = self.config.gemini_responder_models[0]

        self.log_manager.log_info("Налаштування", "Налаштування збережено.")
        if pipeline_changed and self.pipeline_ready:
            self.log_manager.log_info("Налаштування", "Перезапуск аудіо/STT пайплайну з новими параметрами...")
            self._restart_pipeline()

    def _restart_pipeline(self) -> None:
        self._stop_pipeline()
        self.pipeline_ready = False
        self.toolbar.set_pipeline_ready(False)
        threading.Thread(target=self._initialize_pipeline, daemon=True).start()

    def _stop_pipeline(self) -> None:
        self._stop_event.set()
        if self.speaker_recorder is not None:
            self.speaker_recorder.stop()
            self.speaker_recorder = None
        if self.mic_recorder is not None:
            self.mic_recorder.stop()
            self.mic_recorder = None
        self._drain_queue(self.speaker_queue)
        self._drain_queue(self.mic_queue)

    def open_export_dialog(self) -> Path | None:
        from tkinter import filedialog

        default_name = f"session_{self.session_store.session_id}.md"
        selected = filedialog.asksaveasfilename(
            title="Експортувати сесію",
            initialdir=self.config.sessions_dir,
            initialfile=default_name,
            defaultextension=".md",
            filetypes=[
                ("Markdown", "*.md"),
                ("JSON", "*.json"),
                ("Plain text", "*.txt"),
            ],
        )
        if not selected:
            return None
        return self.export_session_to_file(selected)

    def export_session_to_file(self, output_path: str | Path, fmt: str | None = None) -> Path:
        """Export the current SessionStore snapshot to Markdown, JSON, or plain text."""
        saved = export_session(self.session_store.snapshot(), output_path, fmt=fmt)
        self.log_manager.log_info("Сесія", f"Сесію експортовано у {saved}.")
        return saved

    @staticmethod
    def _drain_queue(q: queue.Queue[Any]) -> None:
        while True:
            try:
                q.get_nowait()
            except queue.Empty:
                break

    def on_close(self) -> None:
        if self._refresh_after_id is not None:
            try:
                self.root.after_cancel(self._refresh_after_id)
            except Exception:
                pass
            self._refresh_after_id = None

        for unsub in self._unsubscribers:
            unsub()
        self._unsubscribers.clear()

        self._stop_pipeline()

        snapshot = self.session_store.snapshot()
        if snapshot.transcripts or snapshot.responses:
            try:
                self.session_store.save(self.config.sessions_dir)
            except Exception:
                pass

        self.root.destroy()
