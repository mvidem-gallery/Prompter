# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/app-improvements` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `0/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-022` (`backend`, **ready**): Harden WebSocket session forwarding, recording startup rollback, and live-response IDs
- `T-023` (`frontend`, **ready**): Add WS reconnect state sync, streaming Markdown throttle, transcript search, smart auto-scroll, and keyboard shortcuts
- `T-024` (`architect-ops`, **pending**): Verify E2E and full test suite for app reliability and UX improvements (waiting on T-022, T-023)

## Ready to Launch in Parallel
- `backend` -> `T-022`: Harden WebSocket session forwarding, recording startup rollback, and live-response IDs
- `frontend` -> `T-023`: Add WS reconnect state sync, streaming Markdown throttle, transcript search, smart auto-scroll, and keyboard shortcuts
- **Action:** Launch all 2 roles in parallel in the same turn (`dispatch.py --auto --prepare --json` or `dispatch.py --auto`).

## Review SLA Queue (Backend)
- None

## Review SLA Queue (Frontend)
- None

## Draft Questions & Proposals to Promote
- Question draft: `.agents/architect-ops/draft-t006-tests-e2e-ownership.md`
- No draft proposals

## Open Human Questions
- `.agents/architect/questions/QUESTION-0001.md`

## Active Disputes Requiring Attention
- None

## Correction Requests Targeting Architect
- `COR-001` from `backend` on `.antigravity/trio.yaml`: ownership.backend and commands.backend_test still reference removed root legacy modules (AppLogger.py, AudioRecorder.py, AudioTranscriber.py, TranscriberModels.py, GeminiResponder.py); .antigravity/trio.yaml is protected for role 'backend'. -> Remove the 5 deleted root modules from ownership.backend and update commands.backend_test to 'python -m unittest discover -s tests/backend' and commands.frontend_test to 'python -m unittest discover -s tests/frontend'.
