# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-020` [ready] (`frontend/react-ui-scaffold`): Build React + TypeScript + Tailwind + KaTeX frontend (frontend/) and wire main.py via pywebview [waiting on: T-019]
  - Acceptance: Scaffold frontend/ with Vite, React, TypeScript, Tailwind CSS, lucide-react, react-markdown, remark-math, rehype-katex, katex, and syntax highlighting.
  - Acceptance: Implement typed REST client + reconnecting WebSocket hook matching backend/server/ and .agents/contracts/openapi.yaml.
  - Acceptance: Build Gemini-style unified chat UI with native KaTeX math, syntax-highlighted code blocks with 1-click copy, streaming, stop/regenerate, live transcript context toggle, collapsible TranscriptPane, draggable SplitPanes persisted to layout_ratios, quick Gemini model switcher, SettingsModal, ScalePopover, hidden-by-default LogDrawer, and MD/JSON session export.
  - Acceptance: Run npm install && npm run build in frontend/ and verify production build succeeds cleanly.
  - Acceptance: Update main.py to launch FastAPI + pywebview window by default, retaining --legacy-tk flag for fallback to ui/app.py.
  - Acceptance: Keep existing tests/frontend/ passing and add tests covering main.py CLI/server launch and frontend build.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- None
