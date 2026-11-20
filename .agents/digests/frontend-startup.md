# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-010` [ready] (`frontend/chat-app-wiring`): Wire ui/app.py to multi-turn AI chat, formula rendering, and instrument controls
  - Acceptance: Update ui/app.py (EcouteApp) to host ChatPane + ChatComposer alongside TranscriptPane and upgraded instrument controls.
  - Acceptance: Wire user chat submission, streaming chunks via TOPIC_CHAT, mid-stream cancellation (Stop), regenerate last response, quick-action chips, and 'Use transcript context' toggle.
  - Acceptance: Wire live audio activity indicator, transcript search/filter, new chat / clear chat, and session export including chat history.
  - Acceptance: Add controller/integration tests in tests/frontend/ covering chat send/stream/cancel, formula rendering integration, and instrument controls.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- None
