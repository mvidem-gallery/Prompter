# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-009` [ready] (`frontend/gemini-chat-components`): Build Gemini-style ChatPane, ChatComposer, and upgraded instrument UI components
  - Acceptance: Create ui/components/chat_pane.py with Gemini-style message feed (user prompt bubbles, Gemini-badged assistant responses, embedded rendered formulas via FormulaRenderer, code blocks with copy button, regenerate/copy actions, streaming indicator).
  - Acceptance: Create ui/components/chat_composer.py with Gemini-style rounded input bar (Enter to send, Shift+Enter for newline), Send/Stop button, quick-action prompt chips (Explain, Formula, Code, Summarize), and 'Use transcript context' toggle.
  - Acceptance: Upgrade ui/components/header.py, toolbar.py, transcript_pane.py, and settings_modal.py with modern real-app styling, audio activity indicator, transcript search/filter, and chat/context settings.
  - Acceptance: Keep ResponsePane compatible or cleanly aliased if needed until T-010 wires ui/app.py.
  - Acceptance: Add unit tests in tests/frontend/ for ChatPane, ChatComposer, and upgraded component view-models.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.
- `T-010` [pending] (`frontend/chat-app-wiring`): Wire ui/app.py to multi-turn AI chat, formula rendering, and instrument controls [waiting on: T-009]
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
