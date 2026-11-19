"""Audio device discovery utilities (input microphones and WASAPI loopbacks)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AudioDeviceInfo:
    """Normalized metadata for a host audio device."""

    index: int
    name: str
    sample_rate: int
    channels: int
    is_loopback: bool = False
    is_input: bool = False
    is_output: bool = False


def _to_device_info(raw: dict[str, Any]) -> AudioDeviceInfo:
    max_in = int(raw.get("maxInputChannels", 0) or 0)
    max_out = int(raw.get("maxOutputChannels", 0) or 0)
    return AudioDeviceInfo(
        index=int(raw["index"]),
        name=str(raw.get("name", f"Device {raw['index']}")),
        sample_rate=int(raw.get("defaultSampleRate", 16000) or 16000),
        channels=max_in if max_in > 0 else max_out,
        is_loopback=bool(raw.get("isLoopbackDevice", False)),
        is_input=max_in > 0 and not bool(raw.get("isLoopbackDevice", False)),
        is_output=max_out > 0,
    )


def _get_pyaudio_module(pyaudio_module: Any = None) -> Any:
    if pyaudio_module is not None:
        return pyaudio_module
    import pyaudiowpatch as pyaudio

    return pyaudio


def list_input_devices(pyaudio_module: Any = None) -> list[AudioDeviceInfo]:
    """Return all available non-loopback input devices."""
    pa = _get_pyaudio_module(pyaudio_module)
    devices: list[AudioDeviceInfo] = []
    with pa.PyAudio() as p:
        for idx in range(p.get_device_count()):
            raw = p.get_device_info_by_index(idx)
            if int(raw.get("maxInputChannels", 0) or 0) > 0 and not raw.get("isLoopbackDevice", False):
                devices.append(_to_device_info(raw))
    return devices


def list_loopback_devices(pyaudio_module: Any = None) -> list[AudioDeviceInfo]:
    """Return all available WASAPI loopback devices."""
    pa = _get_pyaudio_module(pyaudio_module)
    devices: list[AudioDeviceInfo] = []
    with pa.PyAudio() as p:
        for raw in p.get_loopback_device_info_generator():
            devices.append(_to_device_info(raw))
    return devices


def find_default_speaker_loopback(pyaudio_module: Any = None) -> AudioDeviceInfo:
    """Locate the WASAPI loopback device matching the system's default output speakers."""
    pa = _get_pyaudio_module(pyaudio_module)
    with pa.PyAudio() as p:
        wasapi_info = p.get_host_api_info_by_type(pa.paWASAPI)
        default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])

        if not default_speakers.get("isLoopbackDevice", False):
            for loopback in p.get_loopback_device_info_generator():
                if default_speakers["name"] in loopback["name"]:
                    default_speakers = loopback
                    break
            else:
                raise RuntimeError("Не знайдено loopback-пристрій для системних динаміків.")

        return _to_device_info(default_speakers)
