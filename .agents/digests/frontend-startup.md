# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-013` [pending] (`frontend/unified-chat-and-scaling`): Unified voice+typed ChatPane, per-widget set_scale(), WidgetScalePopover, and expanded model SettingsModal [waiting on: T-012]
  - Acceptance: Extend ui/components/chat_pane.py to support voice-recognized message role/badge (e.g. role='voice' with speaker label) alongside user and assistant turns in one unified feed.
  - Acceptance: Add set_scale(scale: float) to HeaderBar, ActionToolbar, TranscriptPane, ChatPane (including FormulaRenderer font/DPI scaling), ChatComposer, and LogDrawer.
  - Acceptance: Create ui/components/scale_popover.py (WidgetScalePopover) with independent sliders/steppers for each main-window widget and a 'Reset 100%' button.
  - Acceptance: Upgrade ui/components/settings_modal.py with an expanded Gemini model selector (from AVAILABLE_GEMINI_MODELS + custom model entry) and transcriber model dropdown.
  - Acceptance: Add unit tests in tests/frontend/ covering voice messages in ChatPane, per-widget scaling, WidgetScalePopover, and expanded SettingsModal.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.
- `T-014` [pending] (`frontend/unified-window-wiring`): Wire ui/app.py to unified single-window chat, live model switching, and per-widget scaling [waiting on: T-013]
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
