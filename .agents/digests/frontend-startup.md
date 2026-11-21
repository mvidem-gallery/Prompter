# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-041` [ready] (`frontend/transcript-unified-selection-menu`): Render unified continuous transcript message in non-live mode and 2-option cursor menu (Select / Send selected)
  - Target / Integrate: `src/frontend/src/components/TranscriptPane.tsx`
  - Target / Integrate: `src/frontend/src/components/ChatComposer.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: Pass liveMode: boolean (config?.auto_respond ?? false) and onInsertToChat: (text: string) => void into TranscriptPane in App.tsx.
  - Acceptance: In TranscriptPane.tsx when liveMode is false (non-live default): render all filtered transcript entries as ONE continuous flowing message block (joined cleanly with spaces/paragraphs, without per-phrase card borders or timestamps interrupting text selection), while keeping the 'Надіслати' / 'Очистити' controls for the un-sent buffer. When liveMode is true, keep the per-phrase live entries view.
  - Acceptance: In TranscriptPane.tsx on mouse-up / selection inside the transcript text, render a floating menu near the cursor with two options: 'Select' (calls onInsertToChat(selectedText) and clears selection) and 'Send selected' (calls onSendToChat(selectedText) and clears selection).
  - Acceptance: In ChatComposer.tsx + App.tsx, support inserting text from onInsertToChat into the chat composer textarea (preserving or appending cleanly and focusing composerInputRef so the user can edit before sending).
  - Acceptance: Run npm run build in src/frontend/ and python -m unittest discover -s tests/frontend (updating/adding tests); register as Medium or Big in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
