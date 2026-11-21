# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-040` [ready] (`frontend/transcript-buffer-live-toggle`): Add renewed transcript message box + Send button, cursor Send-Selected popover, and Live lever in ActionToolbar
  - Target / Integrate: `src/frontend/src/components/ActionToolbar.tsx`
  - Target / Integrate: `src/frontend/src/components/TranscriptPane.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `src/ui/components/settings_modal.py`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: Add a 'Live' toggle lever button in src/frontend/src/components/ActionToolbar.tsx (props: liveMode: boolean, onToggleLive: () => void) wired in App.tsx to config.auto_respond via apiClient.updateConfig({ auto_respond: !liveMode }).
  - Acceptance: Update src/frontend/src/components/TranscriptPane.tsx to accept onSendToChat: (text: string) => void (wired to handleSendChat in App.tsx):
  - Acceptance:   1) Maintain a renewed combined message buffer from incoming transcript entries (tracking a sentOffset/cursor so clicking 'Надіслати' sends the accumulated message to chat and advances the cursor, plus an 'Очистити' button to reset/skip).
  - Acceptance:   2) Detect text selection inside TranscriptPane (onMouseUp / onKeyUp / selectionchange within container) and render a floating 'Надіслати виділене' button near the cursor/selection rect (clamped to viewport) that sends the selected text to chat and clears the selection.
  - Acceptance: Update SettingsData.auto_respond default in src/ui/components/settings_modal.py to False for consistency.
  - Acceptance: Run npm run build in src/frontend/ and python -m unittest discover -s tests/frontend (updating/adding tests); register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
