# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/move-code-to-src` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `0/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-028` (`backend`, **ready**): Move backend/ and custom_speech_recognition/ into src/ and update tests/backend/
- `T-029` (`frontend`, **ready**): Move frontend/, ui/, and main.py into src/ and update tests/frontend/
- `T-030` (`architect-ops`, **ready**): Update scripts/run_tests.py, E2E tests, and README.md for src/ layout and verify full suite (waiting on T-028, T-029)

## Ready to Launch in Parallel
- `backend` -> `T-028`: Move backend/ and custom_speech_recognition/ into src/ and update tests/backend/
- `frontend` -> `T-029`: Move frontend/, ui/, and main.py into src/ and update tests/frontend/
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
