# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-017` [pending] (`frontend/formula-fix-and-drag-splitters`): Human-readable LaTeX normalization/fallback, cursor drag splitters, and hide LogDrawer by default [waiting on: T-016]
  - Acceptance: Update ui/rendering/formula_renderer.py to normalize common LaTeX macros (\text{...} -> \mathrm{...}, \textbf, \textit, \dfrac, \tfrac, \implies, \iff, \to, etc.) before matplotlib.mathtext rendering, and upgrade format_fallback() to humanize LaTeX to Unicode instead of raw $...$.
  - Acceptance: Create ui/components/splitter.py (SplitterHandle) with sb_h_double_arrow / sb_v_double_arrow cursors and drag callbacks.
  - Acceptance: Update ui/app.py to wire draggable splitters between TranscriptPane <-> ChatPane, ChatPane <-> ChatComposer, and Workspace <-> LogDrawer, persisting layout_ratios to AppConfig.
  - Acceptance: Ensure LogDrawer is completely hidden by default at startup in ui/app.py (call grid_remove() when initially_visible=False).
  - Acceptance: Add unit tests in tests/frontend/ verifying \text{H} normalization & Unicode fallback, SplitterHandle drag math, and LogDrawer hidden-by-default startup state.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- None
