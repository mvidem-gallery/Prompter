# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/auto-remote-startup` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `1/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-052` (`architect-ops`, **ready**): Bundle remote_whisper_server.py and copy config.json/keys.py into dist/Prompter in scripts/build_exe.py
- `T-053` (`architect-ops`, **ready**): Add --exit-on-disconnect stdin-EOF watchdog to scripts/remote_whisper_server.py for automatic GPU/process cleanup (waiting on T-052)
- `T-054` (`backend`, **ready**): Pass --exit-on-disconnect and keep live SSH stdin pipe in RemoteWhisperTranscriber so server cleans up on disconnect

## Ready to Launch in Parallel
- `architect-ops` -> `T-052`: Bundle remote_whisper_server.py and copy config.json/keys.py into dist/Prompter in scripts/build_exe.py
- `backend` -> `T-054`: Pass --exit-on-disconnect and keep live SSH stdin pipe in RemoteWhisperTranscriber so server cleans up on disconnect
- **Action:** Launch all 2 roles in parallel in the same turn (`dispatch.py --auto --prepare --json` or `dispatch.py --auto`).

## Review SLA Queue (Backend)
- `CHG-018` [medium] (`backend/auto-remote-startup`): Non-breaking extension of RemoteWhisperTranscriber and ServerRuntime: auto-bootstrap remote_whisper_server.py over scp/ssh when /health is unreachable, and pre-warm/reuse RemoteWhisperTranscriber in background on startup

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
