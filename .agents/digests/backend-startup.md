# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-036` [ready] (`backend/remote-whisper-stt`): Add RemoteWhisperTranscriber provider, SSH tunnel manager, AppConfig fields, and /api/transcriber/test-remote
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `src/backend/providers/__init__.py`
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: Create src/backend/providers/remote_whisper.py with RemoteWhisperTranscriber implementing TranscriberProvider (get_transcription(wav_file_path) -> str) via httpx.Client connection pooling against POST /transcribe (multipart file + language, initial_prompt, beam_size, vad_filter, optional Bearer token) and GET /health.
  - Acceptance: Support optional managed SSH local port-forward tunnel (ssh -N -L local_port:127.0.0.1:remote_port ssh_host -p ssh_port -o ExitOnForwardFailure=yes -o ServerAliveInterval=15) inside RemoteWhisperTranscriber (with clean close() / __del__ / pipeline teardown) when remote_ssh_enabled is True.
  - Acceptance: Register mode='remote' in create_transcriber() in src/backend/providers/__init__.py and close previous transcriber cleanly on pipeline restart if it defines close().
  - Acceptance: Add remote_whisper_url (default 'http://127.0.0.1:8765'), remote_whisper_model (default 'large-v3-turbo'), remote_whisper_api_key (default ''), remote_ssh_enabled (False), remote_ssh_host (''), remote_ssh_port (22), remote_ssh_local_port (8765), remote_ssh_remote_port (8765) to AppConfig, ConfigUpdateRequest, and _AUDIO_PIPELINE_RESTART_FIELDS.
  - Acceptance: Add POST /api/transcriber/test-remote in src/backend/server/app.py (accepting optional override payload, probing /health, returning ok, latency_ms, model, device, gpu_name, model_dir, error).
  - Acceptance: Add unit tests in tests/backend/ (mocked httpx & subprocess.Popen) and verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
