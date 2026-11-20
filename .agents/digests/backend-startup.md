# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-012` [ready] (`backend/models-and-widget-scales`): Expand Gemini model catalog, add active_responder_model and per-widget scales to AppConfig
  - Acceptance: Expand backend/core/config.py with AVAILABLE_GEMINI_MODELS (gemini-2.5-pro, gemini-2.5-flash, gemini-2.5-flash-lite, gemini-2.0-flash, gemini-2.0-flash-lite, gemini-3.1-flash-lite, gemini-3.5-flash-lite, gemini-3.8-flash, gemini-4-hydrogen), AVAILABLE_GEMINI_TRANSCRIBER_MODELS, active_responder_model, and widget_scales dict (header, toolbar, transcript, chat, composer, logs; clamped 0.75..1.60).
  - Acceptance: Update GeminiResponder in backend/providers/gemini.py to prioritize active_responder_model (if set) ahead of fallback models and support runtime set_active_model(model_name).
  - Acceptance: Add unit tests in tests/backend/ verifying model catalog, active_responder_model persistence/fallback ordering, and widget_scales clamping/persistence.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
