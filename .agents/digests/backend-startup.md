# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-057` [ready] (`backend/remote-ssh-dir`): Add configurable remote_ssh_dir (e.g. E:\prompter-remote) across AppConfig, RemoteWhisperTranscriber, and ServerRuntime
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/providers/__init__.py`
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: Add remote_ssh_dir: str = '' to AppConfig (src/backend/core/config.py), ConfigUpdateRequest and RemoteWhisperTestRequest (src/backend/server/schemas.py), _AUDIO_PIPELINE_RESTART_FIELDS / _remote_connection_matches / test_remote_transcriber (src/backend/server/app.py), and create_transcriber() (src/backend/providers/__init__.py).
  - Acceptance: In RemoteWhisperTranscriber (src/backend/providers/remote_whisper.py), accept ssh_dir: str = '' in __init__(). When ssh_dir is non-empty, use pathlib.Path(ssh_dir).expanduser() as the remote base directory for mkdir, .venv, remote_whisper_server.py, and pass --project-dir <base> to remote_whisper_server.py so models and HuggingFace cache also live inside ssh_dir. For scp destination on Windows paths like E:\prompter-remote, normalize backslashes to forward slashes (e.g. host:E:/prompter-remote/remote_whisper_server.py). When ssh_dir is empty, keep defaulting to ~/.prompter-remote.
  - Acceptance: Add unit tests in tests/backend/ covering remote_ssh_dir persistence, server schema/test-remote wiring, and RemoteWhisperTranscriber custom ssh_dir bootstrap/scp/--project-dir; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
