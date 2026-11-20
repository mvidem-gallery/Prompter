# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-016` [ready] (`backend/layout-ratios`): Add layout_ratios (transcript_ratio, composer_height, log_height) with clamping and persistence to AppConfig
  - Acceptance: Add layout_ratios: dict[str, float] to AppConfig in backend/core/config.py with defaults (transcript_ratio: 0.38, composer_height: 120.0, log_height: 150.0) and clamping helpers.
  - Acceptance: Ensure AppConfig.load/save persists layout_ratios cleanly alongside widget_scales.
  - Acceptance: Add unit tests in tests/backend/test_core.py verifying layout_ratios defaults, clamping, and JSON round-trip persistence.
  - Acceptance: Register as Medium or Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
