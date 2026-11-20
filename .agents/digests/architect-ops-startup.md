# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-021` [ready] (`architect-ops/react-e2e-and-docs`): Update scripts/run_tests.py, E2E tests, and README.md for React + FastAPI + pywebview stack [waiting on: T-020]
  - Acceptance: Update scripts/run_tests.py to also run frontend TypeScript/Vite build check when frontend/package.json exists.
  - Acceptance: Add E2E tests in tests/e2e/ and .agents/tests/e2e/ verifying FastAPI + WebSocket + built frontend/dist serving and main.py --legacy-tk / default launch.
  - Acceptance: Update README.md with Node.js/npm setup, frontend build, and pywebview desktop launch instructions.
  - Acceptance: Verify scripts/run_tests.py passes all syntax, backend, frontend, and e2e suites.
  - Acceptance: Register change in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
