# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-051` [ready] (`backend/auto-remote-startup`): Auto-bootstrap remote_whisper_server.py over SSH and pre-warm RemoteWhisperTranscriber on app startup
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: In src/backend/providers/remote_whisper.py, add resolve_remote_whisper_server_script() -> Path | None checking frozen _MEIPASS/scripts, exe_dir/scripts, and repo_root/scripts for remote_whisper_server.py.
  - Acceptance: When ssh_enabled=True and ssh_start_command is empty: first open the plain ssh -N -L tunnel and probe /health briefly (e.g. up to 2.0s) in case the server is already running. If /health is not reachable yet and resolve_remote_whisper_server_script() is found, close the plain tunnel, upload remote_whisper_server.py to ~/.prompter-remote/remote_whisper_server.py via scp (respecting ssh_port), and start a shell-agnostic python -c bootstrap command over ssh -L that creates ~/.prompter-remote/.venv (if missing), installs fastapi uvicorn python-multipart faster-whisper (if fastapi/faster_whisper missing), and runs remote_whisper_server.py --port <ssh_remote_port> --model <model> (plus --api-key if set), waiting for /health with a generous bootstrap timeout.
  - Acceptance: In src/backend/server/app.py (ServerRuntime), pre-warm RemoteWhisperTranscriber in a background daemon thread during __init__() when config.transcription_mode == 'remote' and config.remote_ssh_enabled is True (without blocking ServerRuntime.__init__ or FastAPI startup), emitting status/logs to EventBus/LogManager.
  - Acceptance: Reuse the pre-warmed RemoteWhisperTranscriber in start_recording() and test_remote_transcriber() whenever its remote/whisper settings match current config (and keep it alive across stop_recording(), closing it only on shutdown() or when remote/whisper settings change).
  - Acceptance: Add unit tests in tests/backend/test_providers.py and tests/backend/test_server.py (mocking Popen/scp/probe_health) verifying auto-bootstrap fallback, pre-warm reuse across start/stop recording, and shutdown cleanup; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
