# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/windows-exe-launcher` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `0/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-047` (`backend`, **ready**): Support frozen PyInstaller paths for frontend/dist and keys.py/config base dir
- `T-048` (`frontend`, **ready**): Update main.py for frozen PyInstaller execution (freeze_support and exe-relative config.json)
- `T-049` (`architect-ops`, **ready**): Add scripts/build_exe.py (PyInstaller --onedir Prompter.exe + optional Desktop shortcut) and update README.md (waiting on T-047, T-048)

## Ready to Launch in Parallel
- `backend` -> `T-047`: Support frozen PyInstaller paths for frontend/dist and keys.py/config base dir
- `frontend` -> `T-048`: Update main.py for frozen PyInstaller execution (freeze_support and exe-relative config.json)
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
