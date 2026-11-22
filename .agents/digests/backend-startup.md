# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `1/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-054` [ready] (`backend/ssh-exit-on-disconnect`): Pass --exit-on-disconnect and keep live SSH stdin pipe in RemoteWhisperTranscriber so server cleans up on disconnect
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Acceptance: In src/backend/providers/remote_whisper.py, pass --exit-on-disconnect in the auto-bootstrap remote_whisper_server.py command.
  - Acceptance: When launching the SSH command with --exit-on-disconnect (or ssh_start_command), use stdin=subprocess.PIPE (instead of subprocess.DEVNULL) so SSH keeps remote stdin open while the connection is active, and close proc.stdin before proc.terminate() in RemoteWhisperTranscriber.close() so the remote server immediately detects disconnect and frees GPU resources.
  - Acceptance: Add/update unit tests in tests/backend/test_providers.py verifying --exit-on-disconnect is passed and stdin=subprocess.PIPE is used & closed on close(); verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
