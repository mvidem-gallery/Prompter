# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-045` [ready] (`backend/remote-ssh-autostart`): Add remote_ssh_start_command auto-launch + /health readiness wait in RemoteWhisperTranscriber and AppConfig/API
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `src/backend/providers/__init__.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: Add remote_ssh_start_command: str = '' to AppConfig (config.py), ConfigUpdateRequest and RemoteWhisperTestRequest (schemas.py), and _AUDIO_PIPELINE_RESTART_FIELDS (app.py).
  - Acceptance: Update RemoteWhisperTranscriber in src/backend/providers/remote_whisper.py to accept ssh_start_command: str = '' and pass it from create_transcriber() in src/backend/providers/__init__.py and test_remote_transcriber() in src/backend/server/app.py.
  - Acceptance: When ssh_enabled is True and ssh_start_command is non-empty: launch ssh -L <local_port>:127.0.0.1:<remote_port> -p <ssh_port> -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 <ssh_host> <ssh_start_command> (without -N), and wait/poll GET /health until ready (up to 25s, failing fast if proc.poll() exits). When ssh_start_command is empty, keep existing ssh -N -L behavior.
  - Acceptance: Add unit tests in tests/backend/test_providers.py and tests/backend/test_server.py verifying ssh_start_command argv (no -N), /health readiness polling, and config/API roundtrip; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium or Big in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
