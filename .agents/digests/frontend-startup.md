# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-058` [ready] (`frontend/remote-ssh-dir`): Add remote_ssh_dir (Remote Working Dir) input to SettingsModal and API types
  - Target / Integrate: `src/frontend/src/types/api.ts`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: Add remote_ssh_dir?: string; to AppConfig and RemoteWhisperTestRequest in src/frontend/src/types/api.ts.
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx (Auto-SSH Tunnel section), add a Remote Working Dir input bound to draft.remote_ssh_dir ?? '' (placeholder 'E:\prompter-remote') and include remote_ssh_dir in handleSave() and handleTestRemote().
  - Acceptance: Verify npm --prefix src/frontend run build and python -m unittest discover -s tests/frontend pass.
  - Acceptance: Register as Medium in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
