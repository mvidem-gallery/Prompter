# Architect Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Cap Status:** Backend `0/3` | Frontend `0/3`

## Last Sub-Run Exit Signals
- `backend`: _no exit.json_
- `frontend`: _no exit.json_
- `architect-ops`: _no exit.json_

## Active Dispatch Board (`.agents/architect/tasks.yaml`)
- `T-016` (`backend`, **ready**): Add layout_ratios (transcript_ratio, composer_height, log_height) with clamping and persistence to AppConfig
- `T-017` (`frontend`, **pending**): Human-readable LaTeX normalization/fallback, cursor drag splitters, and hide LogDrawer by default (waiting on T-016)
- `T-018` (`architect-ops`, **pending**): Update E2E smoke tests and README.md for human-readable formulas, drag splitters, and hidden logs (waiting on T-017)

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
