# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/remote-rtx3090-stt` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `0/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-036` (`backend`, **ready**): Add RemoteWhisperTranscriber provider, SSH tunnel manager, AppConfig fields, and /api/transcriber/test-remote
- `T-037` (`frontend`, **ready**): Add Remote GPU (SSH / RTX 3090) STT mode, settings fields, and connection test UI in SettingsModal
- `T-038` (`architect-ops`, **ready**): Create scripts/remote_whisper_server.py (with --model-dir) and document RTX 3090 setup in README.md

## Ready to Launch in Parallel
- `backend` -> `T-036`: Add RemoteWhisperTranscriber provider, SSH tunnel manager, AppConfig fields, and /api/transcriber/test-remote
- `frontend` -> `T-037`: Add Remote GPU (SSH / RTX 3090) STT mode, settings fields, and connection test UI in SettingsModal
- `architect-ops` -> `T-038`: Create scripts/remote_whisper_server.py (with --model-dir) and document RTX 3090 setup in README.md
- **Action:** Launch all 3 roles in parallel in the same turn (`dispatch.py --auto --prepare --json` or `dispatch.py --auto`).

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
