# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-031` [ready] (`frontend/move-main-to-root`): Move src/main.py back to repo root main.py and update tests/frontend/
  - Acceptance: Move src/main.py -> main.py at repo root.
  - Acceptance: Ensure main.py adds Path(__file__).resolve().parent / 'src' to sys.path at startup (before importing backend.*) so python main.py runs cleanly from repo root.
  - Acceptance: Update tests/frontend/ (including test_react_and_main.py) to reference root main.py instead of src/main.py and verify python -m unittest discover -s tests/frontend passes.
  - Acceptance: Register as Medium or Big in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
