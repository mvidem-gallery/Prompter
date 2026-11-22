# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-059` [ready] (`frontend/preserve-transcript-selection`): Render transcript chunks as stable keyed spans in TranscriptPane so appending new text never resets user selection
  - Target / Integrate: `src/frontend/src/components/TranscriptPane.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/components/TranscriptPane.tsx (!liveMode continuous transcript card), replace the single concatenated {continuousText} text node with a memoized list of non-empty entries rendered as stable keyed <span> elements (e.g. key={idx} with leading space separator) inside the <p> container, so appending new transcript chunks only appends new DOM <span> nodes without mutating or remounting earlier <span> text nodes.
  - Acceptance: Keep the existing visual continuous-text appearance, Copy button, pending buffer, and floating selection popover working identically.
  - Acceptance: Update/add unit checks in tests/frontend/test_react_and_main.py verifying TranscriptPane renders per-chunk spans instead of replacing a single continuousText node; verify npm --prefix src/frontend run build and python -m unittest discover -s tests/frontend pass.
  - Acceptance: Register as Medium in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
