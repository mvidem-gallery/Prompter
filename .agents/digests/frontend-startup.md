# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-048` [ready] (`frontend/windows-exe-main`): Update main.py for frozen PyInstaller execution (freeze_support and exe-relative config.json)
  - Target / Integrate: `main.py`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In main.py, call multiprocessing.freeze_support() at the start of main() to prevent recursive subprocess spawning in frozen Windows builds.
  - Acceptance: Add get_default_config_path() -> Path in main.py returning Path(sys.executable).resolve().parent / 'config.json' when getattr(sys, 'frozen', False) else DEFAULT_CONFIG_PATH, and use it in _resolve_config_path(argv) when no --config flag is supplied.
  - Acceptance: Keep the pywebview window title as 'Prompter — AI Interview & Chat Assistant' and ensure _SRC_DIR insertion works cleanly both from source and when frozen.
  - Acceptance: Add unit tests in tests/frontend/test_react_and_main.py covering get_default_config_path() / _resolve_config_path() under frozen vs non-frozen sys; verify python -m unittest discover -s tests/frontend passes.
  - Acceptance: Register as Medium in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
