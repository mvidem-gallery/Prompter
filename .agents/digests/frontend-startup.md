# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-004` [ready] (`frontend/app-wiring`): Wire ui/app.py and main.py to modular backend/ and ui/components/
  - Acceptance: Create ui/app.py (EcouteApp) bridging backend/core/events.py, backend/core/config.py, backend/audio/, backend/providers/, and backend/session/ with ui/components/*.
  - Acceptance: Support streaming AI responses, optional mic toggle, audio device & model/prompt selection via settings_modal, and session Markdown/JSON export.
  - Acceptance: Replace monolithic main.py with a thin entrypoint launching ui.app.
  - Acceptance: Add controller/integration tests in tests/frontend/ and verify all frontend tests pass.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- None
