"""Thin application entrypoint launching the modular Ecoute UI."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Sequence

import customtkinter as ctk

from backend.core.config import AppConfig
from ui.app import DEFAULT_CONFIG_PATH, EcouteApp


def resolve_model_mode(argv: Sequence[str]) -> str:
    """Resolve the STT provider mode from CLI flags."""
    if "--gemini" in argv or "--api" in argv:
        return "gemini"
    if "--openai" in argv:
        return "openai"
    if "--local" in argv:
        return "local"
    return "local"


def _resolve_config_path(argv: Sequence[str]) -> Path:
    for idx, arg in enumerate(argv):
        if arg == "--config" and idx + 1 < len(argv):
            return Path(argv[idx + 1])
        if arg.startswith("--config="):
            return Path(arg.split("=", 1)[1])
    return DEFAULT_CONFIG_PATH


def build_startup_config(argv: Sequence[str]) -> tuple[AppConfig, Path]:
    """Load AppConfig from disk and apply explicit CLI overrides."""
    config_path = _resolve_config_path(argv)
    config = AppConfig.load(config_path)

    if any(flag in argv for flag in ("--gemini", "--api", "--openai", "--local")):
        config.transcription_mode = resolve_model_mode(argv)
    if "--mic" in argv:
        config.mic_enabled = True

    return config, config_path


def main(argv: Sequence[str] | None = None) -> None:
    """Launch the Ecoute desktop application."""
    args = sys.argv if argv is None else argv
    config, config_path = build_startup_config(args)

    root = ctk.CTk()
    EcouteApp(root, config=config, config_path=config_path)
    root.mainloop()


if __name__ == "__main__":
    main()
