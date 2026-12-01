"""Application entrypoint launching the React + FastAPI + pywebview desktop UI (or legacy Tk)."""

from __future__ import annotations

import importlib
import multiprocessing
from pathlib import Path
import socket
import sys
import threading
import time
from urllib.parse import quote
from typing import Any, Sequence

_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if Path(_SRC_DIR).is_dir() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from backend.core.config import AppConfig

DEFAULT_CONFIG_PATH = Path("config.json")
DEFAULT_SERVER_HOST = "127.0.0.1"
DEFAULT_SERVER_PORT = 8765


def resolve_model_mode(argv: Sequence[str]) -> str:
    """Resolve the STT provider mode from CLI flags."""
    if "--gemini" in argv or "--api" in argv:
        return "gemini"
    if "--openai" in argv:
        return "openai"
    if "--local" in argv:
        return "local"
    return "local"


def should_use_legacy_tk(argv: Sequence[str]) -> bool:
    """Return True when the user explicitly requests the legacy CustomTkinter UI."""
    return "--legacy-tk" in argv


def resolve_server_port(argv: Sequence[str], default: int = DEFAULT_SERVER_PORT) -> int | None:
    """Parse an explicit --port <N> or --port=<N> CLI override if provided."""
    for idx, arg in enumerate(argv):
        if arg == "--port" and idx + 1 < len(argv):
            try:
                return int(argv[idx + 1])
            except ValueError:
                return default
        if arg.startswith("--port="):
            try:
                return int(arg.split("=", 1)[1])
            except ValueError:
                return default
    return None


def get_default_config_path() -> Path:
    """Return exe-relative config.json when frozen, otherwise DEFAULT_CONFIG_PATH."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "config.json"
    return DEFAULT_CONFIG_PATH


def _resolve_config_path(argv: Sequence[str]) -> Path:
    for idx, arg in enumerate(argv):
        if arg == "--config" and idx + 1 < len(argv):
            return Path(argv[idx + 1])
        if arg.startswith("--config="):
            return Path(arg.split("=", 1)[1])
    return get_default_config_path()


def build_startup_config(argv: Sequence[str]) -> tuple[AppConfig, Path]:
    """Load AppConfig from disk and apply explicit CLI overrides."""
    config_path = _resolve_config_path(argv)
    config = AppConfig.load(config_path)

    if any(flag in argv for flag in ("--gemini", "--api", "--openai", "--local")):
        config.transcription_mode = resolve_model_mode(argv)
    if "--mic" in argv:
        config.mic_enabled = True

    return config, config_path


def _pick_available_port(host: str = DEFAULT_SERVER_HOST, preferred: int = DEFAULT_SERVER_PORT) -> int:
    """Return preferred port if free on host, otherwise bind an ephemeral port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if probe.connect_ex((host, preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ephemeral:
        ephemeral.bind((host, 0))
        return int(ephemeral.getsockname()[1])


def build_app_url(host: str, port: int, token: str) -> str:
    """Return the UI URL carrying the per-launch API token."""
    return f"http://{host}:{port}/?token={quote(token, safe='')}"


def _wait_for_server(
    server: Any,
    host: str,
    port: int,
    timeout: float = 10.0,
    thread: threading.Thread | None = None,
) -> bool:
    """Wait until uvicorn reports started. Return False on timeout or if the server thread died."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if getattr(server, "started", False):
            return True
        if thread is not None and not thread.is_alive():
            return False
        time.sleep(0.05)
    return False


def _report_startup_error(message: str) -> None:
    """Print a startup failure to stderr and, when possible, show a webview error window."""
    print(f"Prompter: {message}", file=sys.stderr)
    try:
        import html
        import webview

        webview.create_window(
            "Prompter — startup error",
            html=f"<body style='font-family:sans-serif;padding:24px'><h2>Prompter failed to start</h2>"
            f"<p>{html.escape(message)}</p></body>",
            width=560,
            height=240,
        )
        webview.start()
    except Exception:  # noqa: BLE001 - the GUI is best-effort only
        pass


def launch_legacy_tk(config: AppConfig, config_path: Path) -> None:
    """Launch the legacy CustomTkinter desktop UI."""
    import customtkinter as ctk
    from ui.app import PrompterApp

    root = ctk.CTk()
    PrompterApp(root, config=config, config_path=config_path)
    root.mainloop()


def launch_webview_app(
    config: AppConfig,
    config_path: Path,
    *,
    host: str = DEFAULT_SERVER_HOST,
    port: int | None = None,
) -> None:
    """Start the FastAPI backend server and open the React UI inside a pywebview window."""
    import uvicorn
    import webview

    server_module = importlib.import_module("backend.server.app")
    server_runtime_cls = getattr(server_module, "ServerRuntime")
    create_app = getattr(server_module, "create_app")
    runtime = server_runtime_cls(config=config, config_path=config_path)
    app = create_app(runtime=runtime)

    preferred = port if port is not None else DEFAULT_SERVER_PORT
    chosen_port = _pick_available_port(host=host, preferred=preferred)
    if port is not None and chosen_port != port:
        print(
            f"Prompter: warning: port {port} is busy, using free port {chosen_port} instead",
            file=sys.stderr,
        )
    uv_config = uvicorn.Config(app, host=host, port=chosen_port, log_level="warning")
    server = uvicorn.Server(uv_config)

    thread = threading.Thread(target=server.run, name="prompter-fastapi", daemon=True)
    thread.start()
    if not _wait_for_server(server, host, chosen_port, thread=thread):
        server.should_exit = True
        thread.join(timeout=3.0)
        _report_startup_error(
            f"the local server failed to start on {host}:{chosen_port} "
            "(port unavailable or server exited during startup)"
        )
        sys.exit(1)

    url = build_app_url(host, chosen_port, str(getattr(runtime, "auth_token", "") or ""))
    # Dev mode (vite on :5173): open http://localhost:5173/?token=... with this token.
    print(f"Prompter: open {url}", flush=True)
    try:
        webview.create_window(
            "Prompter — AI Interview & Chat Assistant",
            url,
            width=1280,
            height=840,
            min_size=(900, 620),
        )
        webview.start()
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


def main(argv: Sequence[str] | None = None) -> None:
    """Launch the Prompter desktop application."""
    multiprocessing.freeze_support()
    args = sys.argv if argv is None else argv
    config, config_path = build_startup_config(args)

    if should_use_legacy_tk(args):
        launch_legacy_tk(config, config_path)
        return

    port = resolve_server_port(args)
    launch_webview_app(config, config_path, port=port)


if __name__ == "__main__":
    main()
