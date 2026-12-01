"""Application controller bridging modular backend services and UI components."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import queue
import re
import threading
import time
from tkinter import messagebox
from typing import Any, Callable, Sequence
import uuid

import customtkinter as ctk

from backend.audio.devices import list_loopback_devices
from backend.audio.recorder import DefaultMicRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import AudioTranscriber, MIC_SPEAKER_LABEL
from backend.core.config import (
    AVAILABLE_CLAUDE_MODELS,
    AppConfig,
    DEFAULT_RESPONDER_MODELS,
    LAYOUT_RATIO_BOUNDS,
    clamp_layout_ratio,
)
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
from backend.providers import GeminiResponder, create_responder, create_transcriber
from backend.session.exporter import export_session
from backend.session.store import SessionStore
from ui.components import (
    AVAILABLE_GEMINI_MODELS,
    AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
    CLEAR_SESSION_CONFIRM,
    CLEAR_SESSION_TITLE,
    ChatComposer,
    ChatPane,
    CommandBar,
    LogDrawer,
    QuickActionChip,
    SettingsData,
    SettingsModal,
    SplitterHandle,
    StatusFooter,
    TranscriptPane,
    WidgetScalePopover,
    compute_horizontal_ratio,
    compute_vertical_size,
    resolve_ai_model,
    stt_models_for,
    stt_signature,
)
from ui.rendering import FormulaRenderer
from ui.theme import (
    APPEARANCE_MODE,
    COLORS,
    COLOR_THEME,
    DEFAULT_WIDGET_SCALES,
    FONTS,
    SPACING,
    WINDOW_MIN_SIZE,
    WINDOW_SIZE,
    WINDOW_TITLE,
    apply_palette,
    clamp_widget_scale,
    normalize_theme,
    recolor_widget_tree,
)

DEFAULT_CONFIG_PATH = Path("config.json")
_DEVICE_INDEX_RE = re.compile(r"^\[(\d+)\]\s+")


class PrompterApp:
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
        self._recording_started_at: float | None = None
        self._applied_signature: tuple[str, str, str] | None = None
        self._scale_popover: WidgetScalePopover | None = None

        self.formula_renderer = FormulaRenderer()
        self._chat_streaming = False
        self._chat_cancel_event: threading.Event | None = None
        self._active_chat_message_id: str | None = None
        self._active_live_response_id: str | None = None
        self.transcript_visible: bool = True
        self._drag_start_ratio: float = 0.0
        self._drag_start_composer_height: float = 0.0
        self._drag_start_log_height: float = 0.0

        self._subscribe_events()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.log_manager.log_info(
            "Система",
            f"Запуск Prompter (режим розпізнавання: {self.config.transcription_mode}).",
        )
        if auto_start:
            threading.Thread(target=self._initialize_pipeline, daemon=True).start()
        self._schedule_ui_refresh()

    def _subscribe_events(self) -> None:
        for topic in (TOPIC_LOG, TOPIC_STATUS, TOPIC_TRANSCRIPT, TOPIC_RESPONSE, TOPIC_CHAT):
            unsub = self.event_bus.subscribe(topic, self._event_queue.put)
            self._unsubscribers.append(unsub)

    def _build_ui(self) -> None:
        theme_name = normalize_theme(getattr(self.config, "ui_theme", APPEARANCE_MODE))
        apply_palette(theme_name)
        ctk.set_appearance_mode(theme_name)
        ctk.set_default_color_theme(COLOR_THEME)
        self.root.title(WINDOW_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(*WINDOW_MIN_SIZE)
        self.root.configure(fg_color=COLORS["bg_app"])

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=0)
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_rowconfigure(2, weight=0)
        self.root.grid_rowconfigure(3, weight=0)
        self.root.grid_rowconfigure(4, weight=0)

        self.command_bar = CommandBar(
            self.root,
            live=self.config.auto_respond,
            mic_enabled=self.config.mic_enabled,
            profiles=self._profile_choices(),
            active_profile_id=self.config.active_prompt_profile_id,
            stt_mode=self.config.transcription_mode,
            stt_model=self._stt_model_for(self.config.transcription_mode),
            transcriber_models=AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
            provider=self._get_provider(),
            ai_model=self._get_active_model(),
            gemini_models=self._get_available_gemini_models(),
            claude_models=self._get_available_claude_models(),
            theme=theme_name,
            on_toggle_recording=self.toggle_recording,
            on_toggle_live=self.on_auto_toggle,
            on_toggle_mic=self.on_mic_toggle,
            on_select_profile=self.select_prompt_profile,
            on_manage_profiles=self.open_settings,
            on_stt_change=self.on_stt_change,
            on_ai_change=self.on_ai_change,
            on_restart_recording=self.restart_recording,
            on_toggle_theme=self.toggle_theme,
            on_open_settings=self.open_settings,
        )
        self.command_bar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(SPACING["xl"], SPACING["md"]),
        )

        self.status_footer = StatusFooter(
            self.root,
            on_manual_respond=self.request_manual_response,
            on_export=self.open_export_dialog,
            on_clear_session=self.confirm_clear_session,
            on_toggle_logs=self.toggle_logs,
            on_open_scale=self.open_scale_popover,
        )
        self.status_footer.grid(
            row=4,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["md"]),
        )
        self.status_footer.update_statuses(self._statuses)

        self.workspace = ctk.CTkFrame(self.root, fg_color="transparent")
        self.workspace.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["lg"]),
        )
        self.workspace.grid_columnconfigure(0, weight=380)
        self.workspace.grid_columnconfigure(1, weight=0)
        self.workspace.grid_columnconfigure(2, weight=620)
        self.workspace.grid_rowconfigure(0, weight=1)

        self.transcript_pane = TranscriptPane(
            self.workspace,
            on_copy=self._copy_text_to_clipboard,
            on_filter_change=self.on_transcript_filter_change,
        )
        self.transcript_pane.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["xs"]))

        self.workspace_splitter = SplitterHandle(
            self.workspace,
            orientation="horizontal",
            on_drag_start=self._on_workspace_drag_start,
            on_drag=self._on_workspace_drag,
            on_drag_end=self._on_splitter_drag_end,
        )
        self.workspace_splitter.grid(row=0, column=1, sticky="ns", padx=SPACING["xs"])

        self.right_panel = ctk.CTkFrame(self.workspace, fg_color="transparent")
        self.right_panel.grid(row=0, column=2, sticky="nsew", padx=(SPACING["xs"], 0))
        self.right_panel.grid_columnconfigure(0, weight=1)
        self.right_panel.grid_rowconfigure(0, weight=0)
        self.right_panel.grid_rowconfigure(1, weight=1)
        self.right_panel.grid_rowconfigure(2, weight=0)
        self.right_panel.grid_rowconfigure(3, weight=0)

        controls_bar = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        controls_bar.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["xs"]))
        controls_bar.grid_columnconfigure(0, weight=1)

        self.transcript_toggle_button = ctk.CTkButton(
            controls_bar,
            text="◧ Сховати транскрипт",
            width=155,
            height=28,
            corner_radius=SPACING["chip_radius"],
            font=FONTS["label"],
            fg_color=COLORS["bg_surface"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_secondary"],
            command=self.toggle_transcript_pane,
        )
        self.transcript_toggle_button.pack(side="left")


        self.chat_pane = ChatPane(
            self.right_panel,
            formula_renderer=self.formula_renderer,
            on_copy_message=self._copy_chat_message,
            on_copy_code=self._copy_code_block,
            on_regenerate=self.regenerate_chat_response,
            on_new_chat=self.new_chat,
        )
        self.chat_pane.grid(row=1, column=0, sticky="nsew", pady=(0, SPACING["xs"]))

        self.composer_splitter = SplitterHandle(
            self.right_panel,
            orientation="vertical",
            on_drag_start=self._on_composer_drag_start,
            on_drag=self._on_composer_drag,
            on_drag_end=self._on_splitter_drag_end,
        )
        self.composer_splitter.grid(row=2, column=0, sticky="ew", pady=SPACING["xs"])

        self.chat_composer = ChatComposer(
            self.right_panel,
            use_transcript_context=self.config.include_transcript_context,
            on_send=self.send_chat_message,
            on_stop=self.stop_chat_generation,
            on_quick_action=self.on_quick_action,
            on_context_toggle=self.on_chat_context_toggle,
        )
        self.chat_composer.grid(row=3, column=0, sticky="ew")

        self.log_splitter = SplitterHandle(
            self.root,
            orientation="vertical",
            on_drag_start=self._on_log_drag_start,
            on_drag=self._on_log_drag,
            on_drag_end=self._on_splitter_drag_end,
        )
        self.log_splitter.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=SPACING["xxl"],
            pady=(0, SPACING["xs"]),
        )
        self.log_splitter.grid_remove()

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
            pady=(0, SPACING["md"]),
        )
        self.log_drawer.grid_remove()
        self.apply_layout_ratios()
        self._apply_initial_widget_scales()

    def _initialize_pipeline(self) -> None:
        try:
            self._stop_event.clear()
            self._applied_signature = self._pipeline_signature()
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
            active_model = self._get_active_gemini_model()
            ordered_models = self._build_ordered_models(active_model)
            if self._get_provider() == "claude":
                responder = create_responder(self.config, self.log_manager, self.event_bus)
            else:
                responder = GeminiResponder(
                    models=ordered_models,
                    response_interval=self.config.response_interval,
                    system_prompt=self.config.interview_system_prompt,
                    chat_system_prompt=self.config.chat_system_prompt,
                    log_manager=self.log_manager,
                    event_bus=self.event_bus,
                )
                if hasattr(responder, "set_active_model"):
                    responder.set_active_model(active_model)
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
        self.command_bar.set_pipeline_ready(True)
        self.status_footer.set_pipeline_ready(True)
        self._set_recording_state(not self.paused)
        self._refresh_restart_state()
        if self.transcriber is not None and not self.transcriber.get_transcript():
            self.transcript_pane.clear()

    def _schedule_ui_refresh(self) -> None:
        self.process_pending_events()
        self._tick_recording_timer()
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
                    self.status_footer.update_statuses(self._statuses)
                    if component == "audio":
                        if "active" in payload or "audio_level" in payload:
                            self.status_footer.set_audio_activity(
                                bool(payload.get("active", False)),
                                float(payload.get("audio_level", 0.0)),
                            )
                        elif payload.get("kind") in ("error", "idle") or self.paused:
                            self.status_footer.set_audio_activity(False, 0.0)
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
                        ts_label = ts.strftime("%H:%M:%S") if ts is not None else ""
                        self.chat_pane.add_voice_message(
                            text,
                            speaker=speaker,
                            timestamp=ts_label,
                        )
                if entries or transcript_text:
                    level = float(payload.get("audio_level", 0.85))
                    self._pulse_audio_activity(level)
            elif event.topic == TOPIC_RESPONSE:
                self._handle_live_response_event(payload)
            elif event.topic == TOPIC_CHAT:
                self._handle_chat_event(payload)

        if new_logs:
            total, errors = self.log_drawer.append_logs(new_logs)
            self.status_footer.update_logs_button(
                visible=self.log_drawer.is_visible,
                total_count=total,
                error_count=errors,
            )

        return processed

    @property
    def recording(self) -> bool:
        """True while the pipeline is running and not paused."""
        return self.pipeline_ready and not self.paused

    def _set_recording_state(self, recording: bool) -> None:
        self._recording_started_at = time.time() if recording else None
        self.command_bar.set_recording(recording, 0.0)

    def _tick_recording_timer(self) -> None:
        if self._recording_started_at is not None:
            self.command_bar.set_elapsed(time.time() - self._recording_started_at)

    def toggle_recording(self) -> None:
        """REC button: pause or resume recording (resume restarts the pipeline if STT/AI changed)."""
        if not self.pipeline_ready:
            return
        if self.paused and self._restart_needed():
            self.restart_recording()
            return
        self.toggle_pause()

    def toggle_pause(self) -> None:
        if self.transcriber is None:
            return
        self.paused = not self.paused
        self.transcriber.set_paused(self.paused)
        self._set_recording_state(not self.paused)
        if self.paused:
            self._reset_audio_activity()

    def restart_recording(self) -> None:
        """Apply the current STT/AI selection by restarting the audio pipeline."""
        if not self.pipeline_ready:
            return
        self.paused = False
        self.log_manager.log_info("Налаштування", "Перезапуск запису з новими параметрами...")
        self._restart_pipeline()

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
        self._active_live_response_id = None
        self._reset_audio_activity()

    def _handle_live_response_event(self, payload: dict[str, Any]) -> None:
        """Route live AI hints (TOPIC_RESPONSE) directly into the unified ChatPane."""
        text = str(payload.get("text", ""))
        model_name = str(payload.get("model_name", ""))
        is_final = bool(payload.get("is_final", False))
        cleared = bool(payload.get("cleared", False))
        ttft = float(payload.get("ttft_seconds", 0.0))
        elapsed = float(payload.get("elapsed_seconds", 0.0))

        if cleared:
            if self._active_live_response_id is not None:
                self.chat_pane.finish_streaming(message_id=self._active_live_response_id)
                self._active_live_response_id = None
            return

        if text:
            if self._active_live_response_id is None:
                self._active_live_response_id = f"live-{uuid.uuid4().hex[:8]}"
            self.chat_pane.set_assistant_message(
                text,
                message_id=self._active_live_response_id,
                streaming=not is_final,
            )

        if is_final:
            if text:
                self.session_store.add_response(
                    text=text,
                    model_name=model_name,
                    ttft_seconds=ttft,
                    elapsed_seconds=elapsed,
                )
            self._active_live_response_id = None

    def apply_layout_ratios(self) -> None:
        """Apply persisted layout_ratios from AppConfig to workspace panes, composer, and log drawer."""
        ratios = getattr(self.config, "layout_ratios", {}) or {}
        transcript_ratio = clamp_layout_ratio("transcript_ratio", ratios.get("transcript_ratio", 0.38))
        composer_height = clamp_layout_ratio("composer_height", ratios.get("composer_height", 120.0))
        log_height = clamp_layout_ratio("log_height", ratios.get("log_height", 150.0))

        if self.transcript_visible:
            left_weight = max(1, int(round(transcript_ratio * 1000)))
            right_weight = max(1, int(round((1.0 - transcript_ratio) * 1000)))
            self.workspace.grid_columnconfigure(0, weight=left_weight)
            self.workspace.grid_columnconfigure(1, weight=0)
            self.workspace.grid_columnconfigure(2, weight=right_weight)
        self.chat_composer.set_height(composer_height)
        self.log_drawer.set_height(log_height)

    def _on_workspace_drag_start(self) -> None:
        ratios = getattr(self.config, "layout_ratios", {}) or {}
        self._drag_start_ratio = clamp_layout_ratio(
            "transcript_ratio", ratios.get("transcript_ratio", 0.38)
        )

    def _on_workspace_drag(self, delta_px: int) -> None:
        if not self.transcript_visible:
            return
        raw_width = self.workspace.winfo_width() if hasattr(self.workspace, "winfo_width") else 1000
        total_width = max(1, int(raw_width or 1000))
        min_r, max_r = LAYOUT_RATIO_BOUNDS["transcript_ratio"]
        new_ratio = compute_horizontal_ratio(
            self._drag_start_ratio,
            delta_px,
            total_width,
            min_ratio=min_r,
            max_ratio=max_r,
        )
        self.config.layout_ratios["transcript_ratio"] = round(new_ratio, 4)
        self.apply_layout_ratios()

    def _on_composer_drag_start(self) -> None:
        ratios = getattr(self.config, "layout_ratios", {}) or {}
        self._drag_start_composer_height = clamp_layout_ratio(
            "composer_height", ratios.get("composer_height", 120.0)
        )

    def _on_composer_drag(self, delta_px: int) -> None:
        min_h, max_h = LAYOUT_RATIO_BOUNDS["composer_height"]
        new_height = compute_vertical_size(
            self._drag_start_composer_height,
            delta_px,
            min_size=min_h,
            max_size=max_h,
            invert=True,
        )
        self.config.layout_ratios["composer_height"] = round(new_height, 1)
        self.chat_composer.set_height(new_height)

    def _on_log_drag_start(self) -> None:
        ratios = getattr(self.config, "layout_ratios", {}) or {}
        self._drag_start_log_height = clamp_layout_ratio(
            "log_height", ratios.get("log_height", 150.0)
        )

    def _on_log_drag(self, delta_px: int) -> None:
        min_h, max_h = LAYOUT_RATIO_BOUNDS["log_height"]
        new_height = compute_vertical_size(
            self._drag_start_log_height,
            delta_px,
            min_size=min_h,
            max_size=max_h,
            invert=True,
        )
        self.config.layout_ratios["log_height"] = round(new_height, 1)
        self.log_drawer.set_height(new_height)

    def _on_splitter_drag_end(self) -> None:
        self.config.save(self.config_path)

    def toggle_transcript_pane(self, visible: bool | None = None) -> bool:
        """Show or collapse the side TranscriptPane for pure single-window chat mode."""
        target = (not self.transcript_visible) if visible is None else bool(visible)
        self.transcript_visible = target
        if target:
            self.apply_layout_ratios()
            self.transcript_pane.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["xs"]))
            self.workspace_splitter.grid(row=0, column=1, sticky="ns", padx=SPACING["xs"])
            self.right_panel.grid(row=0, column=2, sticky="nsew", padx=(SPACING["xs"], 0))
            self.transcript_toggle_button.configure(text="◧ Сховати транскрипт")
        else:
            self.transcript_pane.grid_remove()
            self.workspace_splitter.grid_remove()
            self.workspace.grid_columnconfigure(0, weight=0)
            self.workspace.grid_columnconfigure(1, weight=0)
            self.workspace.grid_columnconfigure(2, weight=1)
            self.right_panel.grid(row=0, column=2, sticky="nsew", padx=0)
            self.transcript_toggle_button.configure(text="◧ Показати транскрипт")
        return self.transcript_visible

    def _get_available_gemini_models(self) -> list[str]:
        models = list(AVAILABLE_GEMINI_MODELS)
        active = getattr(self.config, "active_responder_model", None)
        if (
            isinstance(active, str)
            and active.strip()
            and not active.strip().startswith("claude")
            and active.strip() not in models
        ):
            models.insert(0, active.strip())
        return models

    def _get_available_claude_models(self) -> list[str]:
        models = list(AVAILABLE_CLAUDE_MODELS)
        for name in getattr(self.config, "claude_responder_models", ()) or ():
            if name and name not in models:
                models.append(name)
        return models

    def _get_provider(self) -> str:
        return "claude" if getattr(self.config, "responder_provider", "gemini") == "claude" else "gemini"

    def _get_active_model(self) -> str:
        """Active model of the current provider."""
        if self._get_provider() == "claude":
            return resolve_ai_model(
                "claude",
                str(getattr(self.config, "active_responder_model", "") or ""),
                (),
                self._get_available_claude_models(),
            )
        return self._get_active_gemini_model()

    def _get_active_gemini_model(self) -> str:
        active = getattr(self.config, "active_responder_model", None)
        if isinstance(active, str) and active.strip() and not active.strip().startswith("claude"):
            return active.strip()
        if self.config.gemini_responder_models:
            return self.config.gemini_responder_models[0]
        return AVAILABLE_GEMINI_MODELS[0]

    def _build_ordered_models(self, primary_model: str) -> tuple[str, ...]:
        ordered = [primary_model]
        for model in list(self.config.gemini_responder_models) + list(DEFAULT_RESPONDER_MODELS):
            if model and model not in ordered:
                ordered.append(model)
        return tuple(ordered)

    def set_active_model(self, model_name: str, *, persist: bool = True) -> str:
        """Switch the active Gemini responder model at runtime and persist to config."""
        clean = (model_name or "").strip()
        if not clean:
            return self._get_active_gemini_model()

        self.config.active_responder_model = clean
        self.config.gemini_responder_models = self._build_ordered_models(clean)

        if hasattr(self, "command_bar"):
            self.command_bar.set_ai(
                self._get_provider(),
                self._get_active_model(),
                self._get_available_gemini_models(),
                self._get_available_claude_models(),
            )

        if self.responder is not None:
            if hasattr(self.responder, "set_active_model"):
                self.responder.set_active_model(clean)
            else:
                self.responder.models = self.config.gemini_responder_models
                self.responder.active_model = clean

        if persist:
            self.config.save(self.config_path)
        self.log_manager.log_info("Модель", f"Активна модель Gemini: {clean}")
        return clean

    def _scale_targets(self) -> dict[str, Any]:
        return {
            "header": self.command_bar,
            "toolbar": self.status_footer,
            "transcript": self.transcript_pane,
            "chat": self.chat_pane,
            "composer": self.chat_composer,
            "logs": self.log_drawer,
        }

    def _get_widget_scales(self) -> dict[str, float]:
        raw = getattr(self.config, "widget_scales", None)
        scales = dict(DEFAULT_WIDGET_SCALES)
        if isinstance(raw, dict):
            for key in DEFAULT_WIDGET_SCALES:
                if key in raw:
                    scales[key] = clamp_widget_scale(raw[key])
        return scales

    def _apply_initial_widget_scales(self) -> None:
        scales = self._get_widget_scales()
        self.config.widget_scales = dict(scales)
        for key, target in self._scale_targets().items():
            target.set_scale(scales[key])

    def set_widget_scale(self, widget_key: str, scale: float, *, persist: bool = True) -> float:
        """Apply and persist scale for a single main-window widget."""
        targets = self._scale_targets()
        if widget_key not in targets:
            raise KeyError(f"Unknown widget scale key: {widget_key}")
        applied = targets[widget_key].set_scale(clamp_widget_scale(scale))
        scales = self._get_widget_scales()
        scales[widget_key] = applied
        self.config.widget_scales = scales
        if persist:
            self.config.save(self.config_path)
        return applied

    def reset_widget_scales(
        self,
        scales: dict[str, float] | None = None,
        *,
        persist: bool = True,
    ) -> dict[str, float]:
        """Reset all per-widget scales to 1.0 (or provided defaults) and persist."""
        updated: dict[str, float] = {}
        for key, target in self._scale_targets().items():
            raw_val = (scales or {}).get(key, DEFAULT_WIDGET_SCALES[key])
            updated[key] = target.set_scale(clamp_widget_scale(raw_val))
        self.config.widget_scales = updated
        if persist:
            self.config.save(self.config_path)
        return dict(updated)

    def _on_scale_popover_close(self) -> None:
        self._scale_popover = None

    def open_scale_popover(self) -> WidgetScalePopover:
        """Open (or focus) the floating per-widget scale popover."""
        if self._scale_popover is not None and not getattr(self._scale_popover, "destroyed", False):
            try:
                self._scale_popover.focus_set()
                return self._scale_popover
            except Exception:
                self._scale_popover = None

        self._scale_popover = WidgetScalePopover(
            self.root,
            initial_scales=self._get_widget_scales(),
            on_scale_change=self.set_widget_scale,
            on_reset=self.reset_widget_scales,
            on_close=self._on_scale_popover_close,
        )
        return self._scale_popover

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
            self.log_manager.log_warn("Чат", err_msg)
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
        self.status_footer.set_audio_activity(True, level)
        if self._audio_activity_after_id is not None:
            try:
                self.root.after_cancel(self._audio_activity_after_id)
            except Exception:
                pass
        self._audio_activity_after_id = self.root.after(1500, self._reset_audio_activity)

    def _reset_audio_activity(self) -> None:
        self._audio_activity_after_id = None
        self.status_footer.set_audio_activity(False, 0.0)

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
        state = self.command_bar.live if enabled is None else bool(enabled)
        self.config.auto_respond = state
        self.command_bar.set_live(state)
        if self.responder is not None:
            self.responder.set_auto_respond(state)

    def on_interval_change(self, value: float | int) -> None:
        seconds = max(0, min(5, int(round(value))))
        self.config.response_interval = float(seconds)
        if self.responder is not None:
            self.responder.update_response_interval(seconds)

    def on_mic_toggle(self, enabled: bool | None = None) -> None:
        state = self.command_bar.mic_enabled if enabled is None else bool(enabled)
        self.config.mic_enabled = state
        self.command_bar.set_mic_enabled(state)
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
                    self.command_bar.set_mic_enabled(False)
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
        if visible:
            self.log_splitter.grid()
        else:
            self.log_splitter.grid_remove()
        self.status_footer.update_logs_button(
            visible=visible,
            total_count=self.log_drawer.total_count,
            error_count=self.log_drawer.error_count,
        )

    def copy_response(self) -> None:
        text = self.chat_pane.get_last_assistant_text()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.log_manager.log_info("UI", "Відповідь скопійовано до буфера обміну.")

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
        self.status_footer.update_logs_button(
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

        primary_gemini = self._get_active_gemini_model()
        transcriber_model = str(
            getattr(
                self.config,
                "gemini_transcriber_model",
                AVAILABLE_GEMINI_TRANSCRIBER_MODELS[0],
            )
        )
        return SettingsData(
            stt_mode=self.config.transcription_mode,
            whisper_model=self.config.whisper_model_size,
            gemini_model=primary_gemini,
            gemini_transcriber_model=transcriber_model,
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
            available_gemini_models=self._get_available_gemini_models(),
            available_transcriber_models=AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
            on_save=self.apply_settings,
        )

    def apply_settings(self, data: SettingsData) -> None:
        """Apply updated SettingsData to AppConfig, active pipeline, and persist to disk."""
        prev_transcriber_model = getattr(
            self.config,
            "gemini_transcriber_model",
            AVAILABLE_GEMINI_TRANSCRIBER_MODELS[0],
        )
        pipeline_changed = (
            data.stt_mode != self.config.transcription_mode
            or data.whisper_model != self.config.whisper_model_size
            or data.language != self.config.transcription_language
            or (
                data.stt_mode == "gemini"
                and data.gemini_transcriber_model != prev_transcriber_model
            )
        )

        self.config.transcription_mode = data.stt_mode
        self.config.whisper_model_size = data.whisper_model
        self.config.gemini_transcriber_model = data.gemini_transcriber_model
        self.config.transcription_language = data.language
        self.config.auto_respond = data.auto_respond
        self.config.response_interval = float(data.response_interval)
        if data.system_prompt:
            self.config.interview_system_prompt = data.system_prompt
        self.config.include_transcript_context = bool(data.include_transcript_context)
        if data.chat_system_prompt:
            self.config.chat_system_prompt = data.chat_system_prompt
        self.config.max_chat_history = max(2, int(data.max_chat_history))

        self.set_active_model(data.gemini_model, persist=False)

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

        self.command_bar.set_live(data.auto_respond)
        self._sync_command_bar()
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
            self.paused = False
            self._restart_pipeline()
        else:
            self._refresh_restart_state()

    def _restart_pipeline(self) -> None:
        self._stop_pipeline()
        self.pipeline_ready = False
        self.command_bar.set_pipeline_ready(False)
        self.status_footer.set_pipeline_ready(False)
        self._set_recording_state(False)
        self.command_bar.set_restart_needed(False)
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

    # ------------------------------------------------------------------ command bar controllers
    def _profile_choices(self) -> list[tuple[str, str]]:
        return [
            (str(profile.get("id", "")), str(profile.get("name", profile.get("id", ""))))
            for profile in getattr(self.config, "prompt_profiles", ()) or ()
        ]

    def _stt_model_for(self, mode: str) -> str:
        """Model shown for an STT machine (same values as the React command bar)."""
        if mode == "remote":
            return str(getattr(self.config, "remote_whisper_model", "") or "large-v3-turbo")
        if mode == "gemini":
            return str(getattr(self.config, "gemini_transcriber_model", "") or AVAILABLE_GEMINI_TRANSCRIBER_MODELS[0])
        if mode == "openai":
            return "whisper-1"
        return str(self.config.whisper_model_size or "base")

    def _pipeline_signature(self) -> tuple[str, str, str]:
        mode = self.config.transcription_mode
        return (mode, stt_signature(mode, self._stt_model_for(mode)), self._get_provider())

    def _restart_needed(self) -> bool:
        return (
            self.pipeline_ready
            and self._applied_signature is not None
            and self._applied_signature != self._pipeline_signature()
        )

    def _refresh_restart_state(self) -> None:
        self.command_bar.set_restart_needed(self._restart_needed())

    def _sync_command_bar(self) -> None:
        """Re-read STT / AI / profile selections from the config into the command bar."""
        mode = self.config.transcription_mode
        self.command_bar.set_stt(mode, self._stt_model_for(mode), AVAILABLE_GEMINI_TRANSCRIBER_MODELS)
        self.command_bar.set_ai(
            self._get_provider(),
            self._get_active_model(),
            self._get_available_gemini_models(),
            self._get_available_claude_models(),
        )
        self.command_bar.set_profiles(self._profile_choices(), self.config.active_prompt_profile_id)
        self.command_bar.set_live(self.config.auto_respond)
        self.command_bar.set_mic_enabled(self.config.mic_enabled)

    def on_stt_change(self, mode: str, model: str | None = None) -> None:
        """STT machine/model chosen in the command bar: persist and offer a recording restart."""
        mode = mode if mode in ("local", "remote", "gemini", "openai") else "local"
        self.config.transcription_mode = mode
        self.mode = mode
        clean = (model or "").strip()
        if clean:
            if mode == "local":
                self.config.whisper_model_size = clean
            elif mode == "remote":
                self.config.remote_whisper_model = clean
            elif mode == "gemini":
                self.config.gemini_transcriber_model = clean
        self.command_bar.set_stt(mode, self._stt_model_for(mode), AVAILABLE_GEMINI_TRANSCRIBER_MODELS)
        self.config.save(self.config_path)
        self._refresh_restart_state()

    def on_ai_change(self, provider: str, model: str | None = None) -> None:
        """AI provider/model chosen in the command bar (the active model always stays inside the provider)."""
        provider = "claude" if provider == "claude" else "gemini"
        gemini_models = self._get_available_gemini_models()
        claude_models = self._get_available_claude_models()
        clean = (model or "").strip() or resolve_ai_model(
            provider,
            str(getattr(self.config, "active_responder_model", "") or ""),
            gemini_models,
            claude_models,
        )
        self.config.responder_provider = provider
        if provider == "claude":
            ordered = [clean] + [m for m in self.config.claude_responder_models if m != clean]
            self.config.claude_responder_models = tuple(ordered)
            self.config.active_responder_model = clean
            if self.responder is not None and hasattr(self.responder, "set_active_model"):
                self.responder.set_active_model(clean)
            self.config.save(self.config_path)
            self.log_manager.log_info("Модель", f"Активна модель Claude: {clean}")
        else:
            self.set_active_model(clean)
        self.command_bar.set_ai(provider, clean, self._get_available_gemini_models(), claude_models)
        self._refresh_restart_state()

    def select_prompt_profile(self, profile_id: str) -> None:
        """Activate a prompt profile and copy its prompts into the live config/responder."""
        profile = self.config.get_prompt_profile(profile_id)
        if profile is None:
            return
        self.config.active_prompt_profile_id = profile_id
        self.config.interview_system_prompt = profile["interview_system_prompt"]
        self.config.chat_system_prompt = profile["chat_system_prompt"]
        if self.responder is not None:
            self.responder.system_prompt = self.config.interview_system_prompt
            self.responder.chat_system_prompt = self.config.chat_system_prompt
        self.config.save(self.config_path)
        self.log_manager.log_info("Профіль", f"Активний профіль: {profile.get('name', profile_id)}")

    def toggle_theme(self) -> str:
        """Switch between the dark and light palettes live and persist `ui_theme`."""
        from ui.theme import current_theme

        return self.set_theme("light" if current_theme() == "dark" else "dark")

    def set_theme(self, name: str, *, persist: bool = True) -> str:
        """Apply a palette to every widget (live) and persist `config.ui_theme`."""
        target = normalize_theme(name)
        color_map = apply_palette(target)
        ctk.set_appearance_mode(target)
        self.root.configure(fg_color=COLORS["bg_app"])
        recolor_widget_tree(self.root, color_map)
        self.log_drawer.recolor()
        self.command_bar.set_theme(target)
        self.command_bar.refresh_theme()
        self.status_footer.update_statuses(self._statuses)
        self.config.ui_theme = target
        if persist:
            self.config.save(self.config_path)
        return target

    def confirm_clear_session(self) -> bool:
        """Ask for confirmation, then clear the whole session. Returns True when cleared."""
        if not messagebox.askyesno(CLEAR_SESSION_TITLE, CLEAR_SESSION_CONFIRM, parent=self.root):
            return False
        self.clear_session()
        return True

    def clear_session(self) -> None:
        """Clear transcript, chat and the stored session (the audio pipeline keeps running)."""
        self.stop_chat_generation()
        self.clear_context()
        self.session_store.clear()
        self.chat_pane.clear()
        emit_chat_cleared(self.event_bus)
        self.log_manager.log_info("Сесія", "Сесію очищено.")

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


EcouteApp = PrompterApp
