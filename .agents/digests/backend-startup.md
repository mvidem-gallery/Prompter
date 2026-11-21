# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-047` [ready] (`backend/windows-exe-paths`): Support frozen PyInstaller paths for frontend/dist and keys.py/config base dir
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: In src/backend/server/app.py, add resolve_frontend_dist_dir() -> Path and use it for _DEFAULT_FRONTEND_DIST / create_app(): when getattr(sys, 'frozen', False), check Path(sys._MEIPASS) / 'frontend' / 'dist' (if _MEIPASS exists) or Path(sys.executable).resolve().parent / 'frontend' / 'dist'; otherwise keep Path(__file__).resolve().parents[2] / 'frontend' / 'dist'.
  - Acceptance: In src/backend/core/config.py, add get_runtime_base_dir() -> Path returning Path(sys.executable).resolve().parent when frozen else Path.cwd(), and update load_api_key() so default search_dirs includes Path(sys.executable).resolve().parent when frozen (before Path.cwd()) so keys.py next to Prompter.exe is always discovered.
  - Acceptance: Add unit tests in tests/backend/test_core.py and tests/backend/test_server.py verifying frozen vs non-frozen path resolution (mocking sys.frozen, sys._MEIPASS, sys.executable); verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
