# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-019` [ready] (`backend/fastapi-ws-bridge`): Add FastAPI REST + WebSocket server bridge (backend/server/) and OpenAPI contract
  - Acceptance: Add fastapi, uvicorn, websockets, pywebview, and httpx to requirements.txt (human-approved).
  - Acceptance: Create backend/server/{__init__.py,app.py,ws.py,schemas.py} bridging EventBus, AppConfig, SessionStore, AudioRecorder, AudioTranscriber, and GeminiResponder.
  - Acceptance: Implement REST endpoints: GET /api/health, GET /api/state, PUT /api/config, POST /api/recording/start, POST /api/recording/stop, POST /api/chat/send, POST /api/chat/cancel, POST /api/chat/regenerate, POST /api/chat/clear, POST /api/session/clear, GET /api/session/export.
  - Acceptance: Implement WebSocket /ws streaming EventBus topics (transcript, response, chat, status, log) as JSON frames, and serve frontend/dist static files when present.
  - Acceptance: Write .agents/contracts/openapi.yaml documenting the REST and WebSocket contract.
  - Acceptance: Add unit and API tests in tests/backend/test_server.py (using FastAPI TestClient with mocked audio/LLM providers) and verify all tests/backend/ pass.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
