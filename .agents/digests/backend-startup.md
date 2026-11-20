# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-025` [ready] (`backend/rename-to-prompter`): Rename project branding from Ecoute to Prompter in backend/ and tests/backend/
  - Acceptance: Update Ecoute references to Prompter in backend/__init__.py, backend/core/config.py (ecoute_keys -> prompter_keys), backend/core/logging.py (logger_name='prompter'), backend/server/__init__.py, and backend/server/app.py (FastAPI title/description, thread names).
  - Acceptance: Update tests/backend/test_server.py mock UI string if applicable and verify all tests/backend/ pass.
  - Acceptance: Register as Medium or Big in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
