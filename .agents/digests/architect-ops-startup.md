# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-011` [pending] (`architect-ops/chat-e2e-and-docs`): Add E2E smoke tests for AI chat & formula pipeline and update README.md [waiting on: T-010]
  - Acceptance: Add E2E smoke tests in tests/e2e/ and .agents/tests/e2e/ verifying user chat input -> transcript context -> mocked GeminiResponder stream with LaTeX formulas -> SessionStore/exporter -> UI controller flow.
  - Acceptance: Update README.md with the Gemini-style AI chat, LaTeX formula rendering, and new instrument controls.
  - Acceptance: Verify scripts/run_tests.py passes all syntax, backend, frontend, and e2e suites.
  - Acceptance: Register change in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
