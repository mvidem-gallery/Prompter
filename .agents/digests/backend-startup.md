# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-028` [ready] (`backend/move-to-src`): Move backend/ and custom_speech_recognition/ into src/ and update tests/backend/
  - Acceptance: Move backend/ -> src/backend/ and custom_speech_recognition/ -> src/custom_speech_recognition/.
  - Acceptance: Verify all relative path resolutions in src/backend/ (e.g., frontend/dist in src/backend/server/app.py resolving to src/frontend/dist) work with the src/ layout.
  - Acceptance: Update tests/backend/ (e.g. tests/backend/__init__.py or test imports) so python -m unittest discover -s tests/backend passes directly from repo root without manual PYTHONPATH.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
