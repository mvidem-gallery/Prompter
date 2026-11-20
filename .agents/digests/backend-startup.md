# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-033` [ready] (`backend/chat-file-context`): Add backend file context upload/management API and Gemini prompt/multimodal injection
  - Acceptance: Add ContextFile model/store (in src/backend/session/ or src/backend/server/) supporting UTF-8 text/code files and native Gemini multimodal files (.pdf, .png, .jpg, .jpeg, .webp) with 10 MB per-file limit, sanitized filename, id, name, mime_type, size_bytes, and enabled flag.
  - Acceptance: Add REST endpoints in src/backend/server/app.py + schemas.py: POST /api/context/files (multipart 'files'), GET /api/context/files, PATCH /api/context/files/{file_id} ({enabled: bool}), DELETE /api/context/files/{file_id}, DELETE /api/context/files; include context_files metadata in GET /api/state and emit context_files_updated on TOPIC_SESSION over /ws.
  - Acceptance: Update src/backend/providers/gemini.py and ServerRuntime chat/regenerate calls to inject enabled context files (text/code as [Attached File: <name>] blocks; PDF/images via google.genai.types.Part.from_bytes).
  - Acceptance: Add unit tests in tests/backend/ covering upload, validation/size limit, toggle/delete, state payload, and Gemini context injection; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
