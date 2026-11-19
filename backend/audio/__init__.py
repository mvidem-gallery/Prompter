"""Audio device discovery, recording, and transcription pipeline."""

from backend.audio.devices import (
    AudioDeviceInfo,
    find_default_speaker_loopback,
    list_input_devices,
    list_loopback_devices,
)
from backend.audio.recorder import BaseRecorder, DefaultMicRecorder, DefaultSpeakerRecorder
from backend.audio.transcriber import AudioTranscriber, MIC_SPEAKER_LABEL, REMOTE_SPEAKER_LABEL

__all__ = [
    "AudioDeviceInfo",
    "AudioTranscriber",
    "BaseRecorder",
    "DefaultMicRecorder",
    "DefaultSpeakerRecorder",
    "MIC_SPEAKER_LABEL",
    "REMOTE_SPEAKER_LABEL",
    "find_default_speaker_loopback",
    "list_input_devices",
    "list_loopback_devices",
]
