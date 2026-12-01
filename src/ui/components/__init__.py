"""Modular UI components for Prompter."""

from ui.components.chat_composer import (
    DEFAULT_QUICK_ACTIONS,
    ChatComposer,
    QuickActionChip,
    format_composer_button_state,
)
from ui.components.chat_pane import (
    ChatMessageVM,
    ChatPane,
    format_message_role_label,
    format_streaming_status,
)
from ui.components.command_bar import (
    AI_PROVIDERS,
    CommandBar,
    LOCAL_WHISPER_SIZES,
    MANAGE_PROFILES_LABEL,
    OPENAI_STT_MODEL,
    REMOTE_WHISPER_MODEL_PRESETS,
    RESTART_LABEL,
    STT_MACHINES,
    ai_models_for,
    format_elapsed,
    format_rec_button,
    format_toggle_label,
    resolve_ai_model,
    stt_machine_id,
    stt_machine_label,
    stt_models_for,
    stt_signature,
)
from ui.components.log_drawer import LogDrawer, LogEntry
from ui.components.response_pane import ResponsePane
from ui.components.scale_popover import (
    WIDGET_SCALE_LABELS,
    WidgetScalePopover,
    format_scale_percent,
)
from ui.components.settings_modal import (
    AVAILABLE_GEMINI_MODELS,
    AVAILABLE_GEMINI_TRANSCRIBER_MODELS,
    SettingsData,
    SettingsModal,
)
from ui.components.splitter import (
    SplitterHandle,
    compute_horizontal_ratio,
    compute_vertical_size,
)
from ui.components.status_footer import (
    CLEAR_SESSION_CONFIRM,
    CLEAR_SESSION_TITLE,
    FOOTER_STATUSES,
    StatusFooter,
    format_audio_activity,
    format_logs_button_state,
    format_status_text,
    status_dot_color,
)
from ui.components.transcript_pane import TranscriptPane, filter_transcript_lines

__all__ = [
    "AI_PROVIDERS",
    "AVAILABLE_GEMINI_MODELS",
    "AVAILABLE_GEMINI_TRANSCRIBER_MODELS",
    "CLEAR_SESSION_CONFIRM",
    "CLEAR_SESSION_TITLE",
    "ChatComposer",
    "ChatMessageVM",
    "ChatPane",
    "CommandBar",
    "DEFAULT_QUICK_ACTIONS",
    "FOOTER_STATUSES",
    "LOCAL_WHISPER_SIZES",
    "LogDrawer",
    "LogEntry",
    "MANAGE_PROFILES_LABEL",
    "OPENAI_STT_MODEL",
    "QuickActionChip",
    "REMOTE_WHISPER_MODEL_PRESETS",
    "RESTART_LABEL",
    "ResponsePane",
    "STT_MACHINES",
    "SettingsData",
    "SettingsModal",
    "SplitterHandle",
    "StatusFooter",
    "TranscriptPane",
    "WIDGET_SCALE_LABELS",
    "WidgetScalePopover",
    "ai_models_for",
    "compute_horizontal_ratio",
    "compute_vertical_size",
    "filter_transcript_lines",
    "format_audio_activity",
    "format_composer_button_state",
    "format_elapsed",
    "format_logs_button_state",
    "format_message_role_label",
    "format_rec_button",
    "format_scale_percent",
    "format_status_text",
    "format_streaming_status",
    "format_toggle_label",
    "resolve_ai_model",
    "status_dot_color",
    "stt_machine_id",
    "stt_machine_label",
    "stt_models_for",
    "stt_signature",
]
