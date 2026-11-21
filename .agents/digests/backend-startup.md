# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-039` [ready] (`backend/transcript-manual-default`): Change AppConfig.auto_respond default to False for manual-send-first transcript workflow
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: Change AppConfig.auto_respond default from True to False in src/backend/core/config.py (preserving explicit True values when loaded from JSON or updated via PUT /api/config).
  - Acceptance: Update/add unit tests in tests/backend/ (e.g. test_core.py, test_server.py) verifying AppConfig().auto_respond is False by default and PUT /api/config {auto_respond: true} toggles it cleanly; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
