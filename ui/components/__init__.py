"""Modular UI components for Ecoute."""

from ui.components.header import HeaderBar, StatusSpec, format_pill_text
from ui.components.log_drawer import LogDrawer, LogEntry
from ui.components.response_pane import ResponsePane
from ui.components.settings_modal import SettingsData, SettingsModal
from ui.components.toolbar import (
    ActionToolbar,
    format_interval_label,
    format_logs_button_state,
)
from ui.components.transcript_pane import TranscriptPane

__all__ = [
    "ActionToolbar",
    "HeaderBar",
    "LogDrawer",
    "LogEntry",
    "ResponsePane",
    "SettingsData",
    "SettingsModal",
    "StatusSpec",
    "TranscriptPane",
    "format_interval_label",
    "format_logs_button_state",
    "format_pill_text",
]
