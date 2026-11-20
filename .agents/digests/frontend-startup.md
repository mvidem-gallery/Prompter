# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-023` [ready] (`frontend/ux-and-sync-improvements`): Add WS reconnect state sync, streaming Markdown throttle, transcript search, smart auto-scroll, and keyboard shortcuts
  - Acceptance: Trigger state re-sync (loadState) when useWebSocket reconnects after a drop so missed events are recovered.
  - Acceptance: Throttle heavy MarkdownRenderer re-renders during active streaming while keeping final render immediate.
  - Acceptance: Add transcript search/filter input in TranscriptPane.tsx and smart auto-scroll lock (pause auto-scroll when scrolled up, with a 'Jump to latest' button) in TranscriptPane.tsx and ChatPane.tsx.
  - Acceptance: Add desktop keyboard shortcuts in App.tsx (Esc to cancel generation or close modals, Ctrl/Cmd+K to focus chat composer, Ctrl/Cmd+Shift+R to toggle recording).
  - Acceptance: Run npm run build in frontend/ and verify production bundle + tests/frontend/ pass.
  - Acceptance: Register as Medium or Big in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
