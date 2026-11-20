# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-014` [ready] (`frontend/unified-window-wiring`): Wire ui/app.py to unified single-window chat, live model switching, and per-widget scaling
  - Acceptance: Update ui/app.py to remove the Chat / Live-підказка tab split (ResponsePane) and route voice-recognized transcripts (TOPIC_TRANSCRIPT) and live AI hints (TOPIC_RESPONSE) directly into the single unified ChatPane alongside typed chat messages.
  - Acceptance: Add a toggle to show/collapse the side TranscriptPane for a pure single-window chat mode.
  - Acceptance: Wire quick active Gemini model switching and per-widget scale controls (persisting widget_scales to AppConfig).
  - Acceptance: Add controller/integration tests in tests/frontend/ verifying unified voice+chat rendering, model switching, and per-widget scaling.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- None
