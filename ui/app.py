"""Application controller bridging modular backend services and UI components."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import queue
import re
import threading
import time
from typing import Any, Callable, Sequence
import uuid

import customtkinter as ctk

from backend.audio.devices import list_loopback_devices
from backend.audio.recorder import DefaultMicRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import AudioTranscriber, MIC_SPEAKER_LABEL
from backend.core.config import AppConfig, DEFAULT_RESPONDER_MODELS
from backend.core.events import (
    AppEvent,
    EventBus,
    TOPIC_CHAT,
    TOPIC_LOG,
    TOPIC_RESPONSE,
    TOPIC_STATUS,
    TOPIC_TRANSCRIPT,
    emit_chat_chunk,
    emit_chat_cleared,
    emit_chat_error,
    emit_chat_message,
)
from backend.core.logging import LogManager
from backend.providers import GeminiResponder, create_transcriber
from backend.session.exporter import export_session
from backend.session.store import SessionStore
from ui.components import (
    ActionToolbar,
    ChatComposer,
    ChatPane,
    HeaderBar,
    LogDrawer,
    QuickActionChip,
    ResponsePane,
    SettingsData,
    SettingsModal,
    TranscriptPane,
)
from ui.rendering import FormulaRenderer
from ui.theme import (
    APPEARANCE_MODE,
    COLORS,
    COLOR_THEME,
    FONTS,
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
        self._audio_activity_after_id: Any = None
        self._settings_modal: SettingsModal | None = None

        self.formula_renderer = FormulaRenderer()
        self._chat_streaming = False
        self._chat_cancel_event: threading.Event | None = None
        self._active_chat_message_id: str | None = None
        self._active_right_tab: str = "chat"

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
        for topic in (TOPIC_LOG, TOPIC_STATUS, TOPIC_TRANSCRIPT, TOPIC_RESPONSE, TOPIC_CHAT):
            unsub = self.event_bus.subscribe(topic, self._event_queue.put)
            self._unsubscribers.append(unsub)

    def _build_ui(self) -> None:
        ctk.set_appearance_mode(APPEARANCE_MODE)
        ctk.set_default_color_theme(COLOR_THEME)
        self.root.title(WINDOW_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(*WINDOW_MIN_SIZE)
        self.root.configure(fg_color=COLORS["bg_app"])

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
            on_filter_change=self.on_transcript_filter_change,
        )
        self.transcript_pane.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))

        right_panel = ctk.CTkFrame(workspace, fg_color="transparent")
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(SPACING["sm"], 0))
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(0, weight=0)
        right_panel.grid_rowconfigure(1, weight=1)
        right_panel.grid_rowconfigure(2, weight=0)

        tab_bar = ctk.CTkFrame(right_panel, fg_color="transparent")
        tab_bar.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["xs"]))

        self.chat_tab_button = ctk.CTkButton(
            tab_bar,
            text="✦ Gemini Chat",
            width=128,
            height=28,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["label_bold"],
            fg_color=COLORS["accent_gemini_muted"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["accent_gemini"],
            command=lambda: self.switch_right_tab("chat"),
        )
        self.chat_tab_button.pack(side="left", padx=(0, SPACING["xs"]))

        self.live_tab_button = ctk.CTkButton(
            tab_bar,
            text="Live-підказка",
            width=120,
            height=28,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["label"],
            fg_color=COLORS["bg_surface"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_muted"],
            command=lambda: self.switch_right_tab("live"),
        )
        self.live_tab_button.pack(side="left")

        self.chat_pane = ChatPane(
            right_panel,
            formula_renderer=self.formula_renderer,
            on_copy_message=self._copy_chat_message,
            on_copy_code=self._copy_code_block,
            on_regenerate=self.regenerate_chat_response,
            on_new_chat=self.new_chat,
        )
        self.chat_pane.grid(row=1, column=0, sticky="nsew", pady=(0, SPACING["sm"]))

        self.chat_composer = ChatComposer(
            right_panel,
            use_transcript_context=self.config.include_transcript_context,
            on_send=self.send_chat_message,
            on_stop=self.stop_chat_generation,
            on_quick_action=self.on_quick_action,
            on_context_toggle=self.on_chat_context_toggle,
        )
        self.chat_composer.grid(row=2, column=0, sticky="ew")

        self.response_pane = ResponsePane(right_panel)
        self.response_pane.grid(row=1, column=0, rowspan=2, sticky="nsew")
        self.response_pane.grid_remove()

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
                chat_system_prompt=self.config.chat_system_prompt,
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
                    if component == "audio":
                        if "active" in payload or "audio_level" in payload:
                            self.header_bar.set_audio_activity(
                                bool(payload.get("active", False)),
                                float(payload.get("audio_level", 0.0)),
                            )
                        elif payload.get("kind") in ("error", "idle") or self.paused:
                            self.header_bar.set_audio_activity(False, 0.0)
            elif event.topic == TOPIC_TRANSCRIPT:
                transcript_text = str(payload.get("transcript", ""))
                self.transcript_pane.set_text(
                    transcript_text or "Очікую мовлення співрозмовника..."
                )
                entries = payload.get("entries", ())
                for entry in entries:
                    speaker = str(entry.get("speaker", ""))
                    text = str(entry.get("text", ""))
                    ts_raw = entry.get("timestamp")
                    ts = datetime.fromisoformat(ts_raw) if isinstance(ts_raw, str) and ts_raw else None
                    if speaker and text:
                        self.session_store.add_transcript(speaker, text, timestamp=ts)
                if entries or transcript_text:
                    level = float(payload.get("audio_level", 0.85))
                    self._pulse_audio_activity(level)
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
            elif event.topic == TOPIC_CHAT:
                self._handle_chat_event(payload)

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
        if self.paused:
            self._reset_audio_activity()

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
        self._reset_audio_activity()

    def switch_right_tab(self, tab: str) -> None:
        """Switch right workspace view between Gemini Chat and Live Hint."""
        target = "live" if tab == "live" else "chat"
        self._active_right_tab = target
        if target == "chat":
            self.response_pane.grid_remove()
            self.chat_pane.grid(row=1, column=0, sticky="nsew", pady=(0, SPACING["sm"]))
            self.chat_composer.grid(row=2, column=0, sticky="ew")
            self.chat_tab_button.configure(
                fg_color=COLORS["accent_gemini_muted"],
                text_color=COLORS["accent_gemini"],
                font=FONTS["label_bold"],
            )
            self.live_tab_button.configure(
                fg_color=COLORS["bg_surface"],
                text_color=COLORS["text_muted"],
                font=FONTS["label"],
            )
        else:
            self.chat_pane.grid_remove()
            self.chat_composer.grid_remove()
            self.response_pane.grid(row=1, column=0, rowspan=2, sticky="nsew")
            self.chat_tab_button.configure(
                fg_color=COLORS["bg_surface"],
                text_color=COLORS["text_muted"],
                font=FONTS["label"],
            )
            self.live_tab_button.configure(
                fg_color=COLORS["accent_gemini_muted"],
                text_color=COLORS["accent_gemini"],
                font=FONTS["label_bold"],
            )

    def _get_transcript_context_for_chat(self) -> str | None:
        if not self.chat_composer.is_context_enabled():
            return None
        if self.transcriber is not None:
            live = (self.transcriber.get_transcript() or "").strip()
            if live:
                return live
        entries = self.session_store.snapshot().transcripts
        if entries:
            return "\n".join(f"{e.speaker}: {e.text}" for e in entries)
        return None

    def send_chat_message(self, text: str) -> bool:
        """Submit a user chat prompt and stream Gemini's response asynchronously."""
        clean_text = (text or "").strip()
        if not clean_text or self._chat_streaming:
            return False

        self.switch_right_tab("chat")
        user_msg_id = f"user-{uuid.uuid4().hex[:8]}"
        assistant_msg_id = f"asst-{uuid.uuid4().hex[:8]}"

        history_snapshot = self.session_store.snapshot().chat_messages
        max_hist = max(2, int(self.config.max_chat_history))
        if len(history_snapshot) > max_hist:
            history_snapshot = history_snapshot[-max_hist:]

        transcript_context = self._get_transcript_context_for_chat()

        self.session_store.add_chat_message(
            role="user",
            text=clean_text,
            message_id=user_msg_id,
        )
        self.chat_pane.add_user_message(clean_text, message_id=user_msg_id)
        emit_chat_message(
            self.event_bus,
            role="user",
            text=clean_text,
            message_id=user_msg_id,
        )

        if self.responder is None:
            err_msg = "Gemini асистент ще не ініціалізований."
            self.chat_pane.begin_assistant_message(message_id=assistant_msg_id)
            emit_chat_error(self.event_bus, err_msg, message_id=assistant_msg_id)
            self.log_manager.log_warning("Чат", err_msg)
            return False

        cancel_event = threading.Event()
        self._chat_cancel_event = cancel_event
        self._chat_streaming = True
        self._active_chat_message_id = assistant_msg_id
        self.chat_composer.set_streaming(True)
        self.chat_pane.begin_assistant_message(message_id=assistant_msg_id)

        threading.Thread(
            target=self._run_chat_stream,
            args=(
                clean_text,
                history_snapshot,
                transcript_context,
                cancel_event,
                assistant_msg_id,
            ),
            daemon=True,
        ).start()
        return True

    def _run_chat_stream(
        self,
        message: str,
        history: Sequence[Any],
        transcript_context: str | None,
        cancel_event: threading.Event,
        assistant_msg_id: str,
    ) -> None:
        assert self.responder is not None
        t0 = time.time()
        try:
            for chunk in self.responder.send_chat_message_stream(
                message=message,
                history=history,
                transcript_context=transcript_context,
                cancel_event=cancel_event,
                system_prompt=self.config.chat_system_prompt,
            ):
                if chunk.is_final:
                    elapsed = time.time() - t0
                    self.session_store.add_chat_message(
                        role="assistant",
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        elapsed_seconds=elapsed,
                        cancelled=chunk.cancelled,
                        message_id=assistant_msg_id,
                    )
                    emit_chat_chunk(
                        self.event_bus,
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        is_final=True,
                        cancelled=chunk.cancelled,
                        message_id=assistant_msg_id,
                        elapsed_seconds=elapsed,
                    )
                else:
                    emit_chat_chunk(
                        self.event_bus,
                        text=chunk.text,
                        model_name=chunk.model_name,
                        ttft_seconds=chunk.ttft_seconds,
                        is_final=False,
                        cancelled=False,
                        message_id=assistant_msg_id,
                    )
        except Exception as exc:
            self.log_manager.log_error("Чат", f"Помилка генерації відповіді: {exc}")
            emit_chat_error(self.event_bus, str(exc), message_id=assistant_msg_id)

    def stop_chat_generation(self) -> None:
        """Cancel an in-flight chat streaming response."""
        if self._chat_cancel_event is not None:
            self._chat_cancel_event.set()
        if self._chat_streaming:
            self._chat_streaming = False
            self.chat_composer.set_streaming(False)
            self.chat_pane.finish_streaming(message_id=self._active_chat_message_id)

    def regenerate_chat_response(self, message_id: str | None = None) -> bool:
        """Re-run the user prompt corresponding to the given or latest assistant message."""
        if self._chat_streaming:
            return False
        messages = self.chat_pane.get_messages()
        prompt = ""
        if message_id:
            for idx, msg in enumerate(messages):
                if msg.id == message_id:
                    for prev in reversed(messages[:idx]):
                        if prev.role == "user":
                            prompt = prev.content
                            break
                    break
        if not prompt:
            for msg in reversed(messages):
                if msg.role == "user":
                    prompt = msg.content
                    break
        if not prompt:
            return False
        return self.send_chat_message(prompt)

    def on_quick_action(self, chip: QuickActionChip) -> None:
        """Handle a quick-action prompt chip click."""
        if self._chat_streaming:
            return
        draft = self.chat_composer.get_text()
        if draft:
            self.chat_composer.clear()
            prompt = f"{chip.prompt}\n\n{draft}"
        else:
            prompt = chip.prompt
        self.send_chat_message(prompt)

    def on_chat_context_toggle(self, enabled: bool) -> None:
        """Sync 'Use transcript context' toggle with AppConfig."""
        self.config.include_transcript_context = bool(enabled)

    def new_chat(self) -> None:
        """Clear the active chat conversation while keeping the transcript."""
        self.stop_chat_generation()
        self.session_store.clear_chat()
        self.chat_pane.clear()
        emit_chat_cleared(self.event_bus)
        self.log_manager.log_info("Чат", "Розпочато новий чат.")

    def _handle_chat_event(self, payload: dict[str, Any]) -> None:
        msg_type = str(payload.get("type", ""))
        message_id = payload.get("message_id")
        if msg_type == "message":
            role = str(payload.get("role", "user"))
            text = str(payload.get("text", ""))
            if role == "user" and text:
                if self.chat_pane._find_message(message_id) is None:
                    self.chat_pane.add_user_message(text, message_id=message_id)
            elif role == "assistant" and text:
                self.chat_pane.set_assistant_message(text, message_id=message_id, streaming=False)
        elif msg_type == "chunk":
            text = str(payload.get("text", ""))
            is_final = bool(payload.get("is_final", False))
            cancelled = bool(payload.get("cancelled", False))
            if text or is_final:
                self.chat_pane.set_assistant_message(
                    text,
                    message_id=message_id,
                    streaming=not is_final,
                )
            if is_final:
                self._chat_streaming = False
                self._chat_cancel_event = None
                self._active_chat_message_id = None
                self.chat_composer.set_streaming(False)
                if cancelled:
                    self.log_manager.log_info("Чат", "Генерацію відповіді скасовано.")
        elif msg_type == "error":
            error_text = str(payload.get("error", "Невідома помилка"))
            self.chat_pane.set_assistant_message(
                f"Помилка: {error_text}",
                message_id=message_id,
                streaming=False,
            )
            self._chat_streaming = False
            self._chat_cancel_event = None
            self._active_chat_message_id = None
            self.chat_composer.set_streaming(False)
        elif msg_type == "cleared":
            self.chat_pane.clear()
            self._chat_streaming = False
            self._chat_cancel_event = None
            self._active_chat_message_id = None
            self.chat_composer.set_streaming(False)

    def on_transcript_filter_change(self, _query: str) -> None:
        """Hook for transcript search/filter updates."""
        return None

    def _pulse_audio_activity(self, level: float = 0.85) -> None:
        if self.paused:
            return
        self.header_bar.set_audio_activity(True, level)
        if self._audio_activity_after_id is not None:
            try:
                self.root.after_cancel(self._audio_activity_after_id)
            except Exception:
                pass
        self._audio_activity_after_id = self.root.after(1500, self._reset_audio_activity)

    def _reset_audio_activity(self) -> None:
        self._audio_activity_after_id = None
        self.header_bar.set_audio_activity(False, 0.0)

    def _copy_chat_message(self, text: str) -> None:
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.log_manager.log_info("UI", "Повідомлення чату скопійовано до буфера обміну.")

    def _copy_code_block(self, code: str) -> None:
        if code:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
            self.log_manager.log_info("UI", "Блок коду скопійовано до буфера обміну.")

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
        text = ""
        if self._active_right_tab == "chat":
            text = self.chat_pane.get_last_assistant_text()
        if not text:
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
            include_transcript_context=self.config.include_transcript_context,
            chat_system_prompt=self.config.chat_system_prompt,
            max_chat_history=self.config.max_chat_history,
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
        self.config.include_transcript_context = bool(data.include_transcript_context)
        if data.chat_system_prompt:
            self.config.chat_system_prompt = data.chat_system_prompt
        self.config.max_chat_history = max(2, int(data.max_chat_history))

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
        self.chat_composer.set_context_enabled(self.config.include_transcript_context)

        if self.responder is not None:
            self.responder.set_auto_respond(data.auto_respond)
            self.responder.update_response_interval(data.response_interval)
            self.responder.system_prompt = self.config.interview_system_prompt
            self.responder.chat_system_prompt = self.config.chat_system_prompt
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
        self.stop_chat_generation()
        if self._refresh_after_id is not None:
            try:
                self.root.after_cancel(self._refresh_after_id)
            except Exception:
                pass
            self._refresh_after_id = None

        if self._audio_activity_after_id is not None:
            try:
                self.root.after_cancel(self._audio_activity_after_id)
            except Exception:
                pass
            self._audio_activity_after_id = None

        for unsub in self._unsubscribers:
            unsub()
        self._unsubscribers.clear()

        self._stop_pipeline()

        snapshot = self.session_store.snapshot()
        if snapshot.transcripts or snapshot.responses or snapshot.chat_messages:
            try:
                self.session_store.save(self.config.sessions_dir)
            except Exception:
                pass

        self.root.destroy()
