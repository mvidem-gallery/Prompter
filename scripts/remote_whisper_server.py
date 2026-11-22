"""Standalone FastAPI + faster-whisper STT server for a remote GPU host (e.g. RTX 3090).

Run on the GPU machine and forward port 8766 over SSH to the local Windows laptop:
    ssh -N -L 8766:127.0.0.1:8766 user@gpu-host

Dependencies on the remote GPU machine:
    pip install fastapi uvicorn python-multipart faster-whisper
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import gc
import hmac
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import traceback
from typing import Any, Callable
import wave

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
import uvicorn


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8766
DEFAULT_MODEL = "large-v3-turbo"


@dataclass(frozen=True)
class ServerPaths:
    """Resolved storage paths for Whisper models and HuggingFace cache."""

    project_dir: str | None
    model_dir: str | None
    hf_home: str | None


def resolve_server_paths(
    project_dir: str | None = None,
    model_dir: str | None = None,
) -> ServerPaths:
    """Resolve --project-dir / --model-dir with environment variable fallbacks.

    Precedence:
      - project_dir: CLI flag -> PROMPTER_REMOTE_DIR
      - model_dir:   CLI flag -> PROMPTER_MODEL_DIR -> <project_dir>/models
      - hf_home:     <project_dir>/.cache/huggingface (when project_dir is set)
    """
    raw_project = (project_dir or os.environ.get("PROMPTER_REMOTE_DIR", "")).strip()
    resolved_project = str(Path(raw_project).expanduser().resolve()) if raw_project else None

    raw_model_dir = (model_dir or os.environ.get("PROMPTER_MODEL_DIR", "")).strip()
    if raw_model_dir:
        resolved_model_dir = str(Path(raw_model_dir).expanduser().resolve())
    elif resolved_project:
        resolved_model_dir = str(Path(resolved_project) / "models")
    else:
        resolved_model_dir = None

    hf_home = str(Path(resolved_project) / ".cache" / "huggingface") if resolved_project else None
    return ServerPaths(
        project_dir=resolved_project,
        model_dir=resolved_model_dir,
        hf_home=hf_home,
    )


def configure_environment(paths: ServerPaths) -> None:
    """Ensure model/cache directories exist and set HF_HOME before importing faster_whisper."""
    if paths.model_dir:
        Path(paths.model_dir).mkdir(parents=True, exist_ok=True)
    if paths.hf_home:
        Path(paths.hf_home).mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", paths.hf_home)

    if os.name == "nt":
        nvidia_root = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
        if nvidia_root.is_dir():
            for bin_dir in nvidia_root.glob("*/bin"):
                if bin_dir.is_dir():
                    bin_str = str(bin_dir)
                    os.environ["PATH"] = bin_str + os.pathsep + os.environ.get("PATH", "")
                    if hasattr(os, "add_dll_directory"):
                        try:
                            os.add_dll_directory(bin_str)
                        except OSError:
                            pass


def detect_runtime(
    device: str = "auto",
    compute_type: str = "auto",
) -> tuple[str, str, bool, str | None]:
    """Detect CUDA availability, GPU name, and resolve device/compute_type."""
    cuda_available = False
    gpu_name: str | None = None

    try:
        import torch

        cuda_available = bool(torch.cuda.is_available())
        if cuda_available:
            try:
                gpu_name = torch.cuda.get_device_name(0)
            except Exception:
                gpu_name = "CUDA GPU"
    except Exception:
        try:
            import ctranslate2

            cuda_available = ctranslate2.get_cuda_device_count() > 0
            if cuda_available:
                gpu_name = "CUDA GPU"
        except Exception:
            cuda_available = False

    resolved_device = ("cuda" if cuda_available else "cpu") if device == "auto" else device
    if compute_type == "auto":
        resolved_compute_type = "float16" if resolved_device == "cuda" else "int8"
    else:
        resolved_compute_type = compute_type

    return resolved_device, resolved_compute_type, cuda_available, gpu_name


def load_whisper_model(
    model_name: str,
    device: str,
    compute_type: str,
    model_dir: str | None = None,
) -> Any:
    """Load faster_whisper.WhisperModel with optional download_root override."""
    from faster_whisper import WhisperModel

    kwargs: dict[str, Any] = {
        "device": device,
        "compute_type": compute_type,
    }
    if model_dir:
        kwargs["download_root"] = model_dir
    return WhisperModel(model_name, **kwargs)


def release_model_resources(state: dict[str, Any]) -> None:
    """Release the loaded Whisper model reference and free CPU/GPU memory."""
    state["model"] = None
    gc.collect()
    torch_mod = sys.modules.get("torch")
    if torch_mod is not None:
        try:
            if torch_mod.cuda.is_available():
                torch_mod.cuda.empty_cache()
        except Exception:
            pass


def start_stdin_disconnect_watchdog(
    server: Any,
    state: dict[str, Any],
    stdin: Any = None,
    grace_seconds: float = 3.0,
    exit_fn: Callable[[int], None] = os._exit,
) -> threading.Thread:
    """Start a daemon thread that shuts down the server when stdin closes (EOF/error)."""
    stream = sys.stdin if stdin is None else stdin

    def _watch() -> None:
        reader = getattr(stream, "buffer", stream) if stream is not None else None
        if reader is not None:
            while True:
                try:
                    chunk = reader.read(1)
                except (OSError, ValueError, EOFError):
                    break
                if not chunk:
                    break
        print("[remote_whisper_server] stdin closed; releasing model and shutting down...")
        release_model_resources(state)
        server.should_exit = True
        if grace_seconds > 0:
            time.sleep(grace_seconds)
        exit_fn(0)

    thread = threading.Thread(target=_watch, name="stdin-disconnect-watchdog", daemon=True)
    thread.start()
    return thread


def create_app(
    model: Any,
    model_name: str,
    device: str,
    compute_type: str,
    cuda_available: bool,
    gpu_name: str | None,
    model_dir: str | None,
    api_key: str = "",
) -> FastAPI:
    """Build the FastAPI application exposing /health and /transcribe."""
    app = FastAPI(title="Prompter Remote Whisper STT Server", version="1.0.0")
    infer_lock = threading.Lock()
    state: dict[str, Any] = {"model": model, "model_name": model_name}
    app.state.whisper_state = state
    expected_token = api_key.strip()

    def _ensure_model(requested_model: str | None) -> tuple[Any, str]:
        target = (requested_model or "").strip()
        if not target or target == state["model_name"]:
            return state["model"], state["model_name"]
        # Release previous model before loading the new one to avoid VRAM spikes.
        release_model_resources(state)
        print(f"[remote_whisper_server] Switching model {state['model_name']!r} -> {target!r}...")
        state["model"] = load_whisper_model(
            model_name=target,
            device=device,
            compute_type=compute_type,
            model_dir=model_dir,
        )
        state["model_name"] = target
        return state["model"], state["model_name"]

    def verify_bearer_token(authorization: str | None = Header(default=None)) -> None:
        if not expected_token:
            return
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid Bearer token.",
            )
        provided = authorization[len("Bearer ") :].strip()
        if not hmac.compare_digest(provided, expected_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Bearer token.",
            )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "model": state["model_name"],
            "device": device,
            "compute_type": compute_type,
            "cuda_available": cuda_available,
            "gpu_name": gpu_name,
            "model_dir": model_dir,
        }

    def _decode_wav_bytes_to_float32_16k(wav_bytes: bytes) -> Any:
        import numpy as np

        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())

        if not raw_frames:
            return np.array([], dtype=np.float32)

        if sample_width == 1:
            audio = (np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        elif sample_width == 2:
            audio = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
        elif sample_width == 4:
            audio = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            raise ValueError(f"Unsupported WAV sample width: {sample_width}")

        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1)

        target_sr = 16000
        if sample_rate != target_sr and len(audio) > 1:
            target_len = max(1, int(round(len(audio) * target_sr / sample_rate)))
            x_old = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
            x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
            audio = np.interp(x_new, x_old, audio).astype(np.float32)

        return audio.astype(np.float32, copy=False)

    def _run_transcription(
        audio_input: Any,
        language: str | None,
        initial_prompt: str | None,
        beam_size: int,
        vad_filter: bool,
        requested_model: str | None,
    ) -> tuple[str, float, str]:
        t0 = time.perf_counter()
        if hasattr(audio_input, "__len__") and not isinstance(audio_input, str) and len(audio_input) == 0:
            return "", 0.0, state["model_name"]

        transcribe_kwargs: dict[str, Any] = {
            "beam_size": max(1, beam_size),
            "vad_filter": vad_filter,
            "vad_parameters": {"min_silence_duration_ms": 500, "threshold": 0.5},
            "condition_on_previous_text": False,
            "without_timestamps": True,
            "no_speech_threshold": 0.5,
            "log_prob_threshold": -1.0,
            "compression_ratio_threshold": 2.2,
        }
        if language and language.strip():
            transcribe_kwargs["language"] = language.strip()
        if initial_prompt and initial_prompt.strip():
            transcribe_kwargs["initial_prompt"] = initial_prompt.strip()

        with infer_lock:
            active_model, active_model_name = _ensure_model(requested_model)
            segments, _ = active_model.transcribe(audio_input, **transcribe_kwargs)
            parts: list[str] = []
            for seg in segments:
                text_part = getattr(seg, "text", "").strip()
                if not text_part:
                    continue
                no_speech_prob = getattr(seg, "no_speech_prob", 0.0)
                avg_logprob = getattr(seg, "avg_logprob", 0.0)
                if no_speech_prob is not None and no_speech_prob > 0.55:
                    continue
                if avg_logprob is not None and avg_logprob < -1.0:
                    continue
                parts.append(text_part)
        elapsed = time.perf_counter() - t0
        return " ".join(parts).strip(), round(elapsed, 4), active_model_name

    @app.post("/transcribe", dependencies=[Depends(verify_bearer_token)])
    async def transcribe(
        file: UploadFile = File(...),
        language: str | None = Form(default=None),
        initial_prompt: str | None = Form(default=None),
        beam_size: int = Form(default=1),
        vad_filter: bool = Form(default=True),
        model: str | None = Form(default=None),
    ) -> dict[str, Any]:
        payload = await file.read()
        if not payload:
            return {"text": "", "elapsed_seconds": 0.0, "model": state["model_name"]}

        suffix = Path(file.filename or "audio.wav").suffix.lower() or ".wav"
        tmp_path: str | None = None
        try:
            audio_input: Any
            if suffix == ".wav":
                audio_input = _decode_wav_bytes_to_float32_16k(payload)
            else:
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                    tmp.write(payload)
                    tmp_path = tmp.name
                audio_input = tmp_path

            text, elapsed_seconds, used_model = await asyncio.to_thread(
                _run_transcription,
                audio_input,
                language,
                initial_prompt,
                beam_size,
                vad_filter,
                model,
            )
            return {
                "text": text,
                "elapsed_seconds": elapsed_seconds,
                "model": used_model,
            }
        except HTTPException:
            raise
        except Exception as exc:
            traceback.print_exc()
            raise HTTPException(
                status_code=500,
                detail=f"{type(exc).__name__}: {exc}",
            ) from exc
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    return app


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the remote Whisper STT server."""
    parser = argparse.ArgumentParser(
        description="Run a standalone faster-whisper HTTP STT server for Prompter."
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Bind host (default: {DEFAULT_HOST}; keep 127.0.0.1 when using SSH tunneling).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Bind port (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"faster-whisper model name or local path (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--project-dir",
        default=None,
        help=(
            "Optional base directory on the remote GPU PC (falls back to PROMPTER_REMOTE_DIR). "
            "Defaults models to <project-dir>/models and HF_HOME to <project-dir>/.cache/huggingface."
        ),
    )
    parser.add_argument(
        "--model-dir",
        default=None,
        help=(
            "Optional explicit model download/cache directory "
            "(falls back to PROMPTER_MODEL_DIR; passed as WhisperModel(..., download_root=...))."
        ),
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="Inference device: auto, cuda, or cpu (default: auto).",
    )
    parser.add_argument(
        "--compute-type",
        default="auto",
        help="CTranslate2 compute type: auto, float16, int8_float16, int8, float32 (default: auto).",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="Optional Bearer token for /transcribe (falls back to PROMPTER_REMOTE_STT_TOKEN).",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Load the model and verify runtime/GPU detection, then exit without starting HTTP server.",
    )
    parser.add_argument(
        "--exit-on-disconnect",
        action="store_true",
        default=False,
        help="Exit and release GPU/model resources when stdin closes (useful for SSH-managed sessions).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for scripts/remote_whisper_server.py."""
    args = parse_args(argv)
    paths = resolve_server_paths(project_dir=args.project_dir, model_dir=args.model_dir)
    configure_environment(paths)

    device, compute_type, cuda_available, gpu_name = detect_runtime(
        device=args.device,
        compute_type=args.compute_type,
    )
    api_key = (
        args.api_key
        if args.api_key is not None
        else os.environ.get("PROMPTER_REMOTE_STT_TOKEN", "")
    )

    print(
        f"[remote_whisper_server] Loading model={args.model!r} "
        f"(device={device}, compute_type={compute_type}, cuda={cuda_available}, "
        f"gpu={gpu_name!r}, model_dir={paths.model_dir!r})"
    )
    model = load_whisper_model(
        model_name=args.model,
        device=device,
        compute_type=compute_type,
        model_dir=paths.model_dir,
    )
    if args.check_only:
        print("[remote_whisper_server] Check passed: model loaded successfully.")
        return 0

    app = create_app(
        model=model,
        model_name=args.model,
        device=device,
        compute_type=compute_type,
        cuda_available=cuda_available,
        gpu_name=gpu_name,
        model_dir=paths.model_dir,
        api_key=api_key,
    )
    model = None
    server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port))
    if args.exit_on_disconnect:
        start_stdin_disconnect_watchdog(server=server, state=app.state.whisper_state)
    try:
        server.run()
    finally:
        release_model_resources(app.state.whisper_state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
