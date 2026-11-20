# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-029` [ready] (`frontend/move-to-src`): Move frontend/, ui/, and main.py into src/ and update tests/frontend/
  - Acceptance: Move frontend/ -> src/frontend/, ui/ -> src/ui/, and main.py -> src/main.py.
  - Acceptance: Ensure src/main.py adds its parent directory (src/) to sys.path at startup so python src/main.py runs cleanly from repo root without manual PYTHONPATH.
  - Acceptance: Update tests/frontend/ (path setup and any path assertions for src/main.py and src/frontend/) so python -m unittest discover -s tests/frontend passes directly from repo root.
  - Acceptance: Verify npm run build (or npm install && npm run build if needed) succeeds in src/frontend/.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
