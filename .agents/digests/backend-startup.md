# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-022` [ready] (`backend/server-reliability-fixes`): Harden WebSocket session forwarding, recording startup rollback, and live-response IDs
  - Acceptance: Include TOPIC_SESSION in WS_TOPICS in backend/server/ws.py so session_cleared and chat_cleared events are forwarded over /ws.
  - Acceptance: Add try/except rollback in ServerRuntime.start_recording() (backend/server/app.py) to stop/cleanup already-started recorders if a subsequent step fails, and track/join worker threads on stop_recording().
  - Acceptance: Log a clear warning/status when audio-pipeline config (mic_enabled, device indices, transcription_mode) is updated while recording is active.
  - Acceptance: Add unit tests in tests/backend/test_server.py covering TOPIC_SESSION WebSocket forwarding, start_recording() failure rollback, and thread cleanup.
  - Acceptance: Register as Medium or Big in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
