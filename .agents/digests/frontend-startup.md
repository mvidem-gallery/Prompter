# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-034` [ready] (`frontend/chat-file-context`): Add file attachment button, drag-and-drop, and context file chips in ChatComposer and App
  - Acceptance: Add ContextFileMeta interface ({id, name, mime_type, size_bytes, enabled}) and context_files?: ContextFileMeta[] on AppState in src/frontend/src/types/api.ts.
  - Acceptance: Add uploadContextFiles(files: File[]), toggleContextFile(id: string, enabled: boolean), removeContextFile(id: string), and clearContextFiles() in src/frontend/src/api/client.ts matching backend /api/context/files endpoints.
  - Acceptance: Update src/frontend/src/components/ChatComposer.tsx with a Paperclip attach button (<input type='file' multiple />), drag-and-drop file upload, and compact attached-file chips (name, size/type badge, click to toggle enabled/muted, x to remove, Clear all when >1).
  - Acceptance: Wire context_files state and /ws context_files_updated handling in src/frontend/src/App.tsx.
  - Acceptance: Run npm run build in src/frontend/ and python -m unittest discover -s tests/frontend (updating/adding tests); register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
