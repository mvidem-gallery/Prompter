# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-044` [ready] (`frontend/ui-improvements`): Add Clear Transcript & Copy Transcript buttons, in-place WS phrase updates, and energy_threshold slider in SettingsModal
  - Target / Integrate: `src/frontend/src/types/api.ts`
  - Target / Integrate: `src/frontend/src/api/client.ts`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `src/frontend/src/components/TranscriptPane.tsx`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: Add is_new_phrase?: boolean to TranscriptEntry in src/frontend/src/types/api.ts and clearTranscript() calling POST /api/transcript/clear in src/frontend/src/api/client.ts.
  - Acceptance: In src/frontend/src/App.tsx: handle 'transcript_cleared' on TOPIC_SESSION (setTranscript([])), handle is_new_phrase === false on TOPIC_TRANSCRIPT (update last matching-speaker entry in-place instead of appending duplicate growing phrases), and pass onClearTranscript to TranscriptPane.
  - Acceptance: In src/frontend/src/components/TranscriptPane.tsx: add a Clear Transcript button (Trash2 icon + 'Очистити' in header, disabled when entries.length === 0, calling onClearTranscript and resetting sentOffset/selection) AND a Copy Transcript button (Copy/Check icon in header copying continuous/filtered text to clipboard).
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx: add an Audio Sensitivity (energy_threshold) slider/number input (range 100..4000, step 50) and save it in handleSubmit.
  - Acceptance: Run npm run build in src/frontend/ and python -m unittest discover -s tests/frontend (updating/adding tests); register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
