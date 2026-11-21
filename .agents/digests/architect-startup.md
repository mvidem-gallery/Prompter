# Architect Startup Digest
- **Prompt Integration Branch:** `prompt/windows-exe-launcher` (active)
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `1/3` | Frontend `1/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-049` (`architect-ops`, **ready**): Add scripts/build_exe.py (PyInstaller --onedir Prompter.exe + optional Desktop shortcut) and update README.md

## Ready to Launch in Parallel
- `architect-ops` -> `T-049`: Add scripts/build_exe.py (PyInstaller --onedir Prompter.exe + optional Desktop shortcut) and update README.md

## Review SLA Queue (Backend)
- `CHG-016` [medium] (`backend/windows-exe-paths`): Non-breaking frozen PyInstaller path support: add resolve_frontend_dist_dir() in src/backend/server/app.py and get_runtime_base_dir() + frozen executable dir keys.py lookup in src/backend/core/config.py

## Review SLA Queue (Frontend)
- `CHG-F-020` [medium] (`frontend/windows-exe-main`): Non-breaking frozen-exe compatibility in main.py: add multiprocessing.freeze_support(), get_default_config_path() for exe-relative config.json, and safe _SRC_DIR check with unit tests

## Draft Questions & Proposals to Promote
- Question draft: `.agents/architect-ops/draft-t006-tests-e2e-ownership.md`
- No draft proposals

## Open Human Questions
- `.agents/architect/questions/QUESTION-0001.md`

## Active Disputes Requiring Attention
- None

## Correction Requests Targeting Architect
- `COR-001` from `backend` on `.antigravity/trio.yaml`: ownership.backend and commands.backend_test still reference removed root legacy modules (AppLogger.py, AudioRecorder.py, AudioTranscriber.py, TranscriberModels.py, GeminiResponder.py); .antigravity/trio.yaml is protected for role 'backend'. -> Remove the 5 deleted root modules from ownership.backend and update commands.backend_test to 'python -m unittest discover -s tests/backend' and commands.frontend_test to 'python -m unittest discover -s tests/frontend'.
