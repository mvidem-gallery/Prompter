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
from ui.components.header import (
    HeaderBar,
    StatusSpec,
    format_audio_activity,
    format_pill_text,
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
from ui.components.toolbar import (
    ActionToolbar,
    format_interval_label,
    format_logs_button_state,
)
from ui.components.transcript_pane import TranscriptPane, filter_transcript_lines

__all__ = [
    "AVAILABLE_GEMINI_MODELS",
    "AVAILABLE_GEMINI_TRANSCRIBER_MODELS",
    "ActionToolbar",
    "ChatComposer",
    "ChatMessageVM",
    "ChatPane",
    "DEFAULT_QUICK_ACTIONS",
    "HeaderBar",
    "LogDrawer",
    "LogEntry",
    "QuickActionChip",
    "ResponsePane",
    "SettingsData",
    "SettingsModal",
    "SplitterHandle",
    "StatusSpec",
    "TranscriptPane",
    "WIDGET_SCALE_LABELS",
    "WidgetScalePopover",
    "compute_horizontal_ratio",
    "compute_vertical_size",
    "filter_transcript_lines",
    "format_audio_activity",
    "format_composer_button_state",
    "format_interval_label",
    "format_logs_button_state",
    "format_message_role_label",
    "format_pill_text",
    "format_scale_percent",
    "format_streaming_status",
]
