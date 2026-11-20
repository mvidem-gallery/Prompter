# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-030` [ready] (`architect-ops/move-to-src`): Update scripts/run_tests.py, E2E tests, and README.md for src/ layout and verify full suite [waiting on: T-028, T-029]
  - Acceptance: Update scripts/run_tests.py to compile/test src/ and run frontend build in src/frontend/.
  - Acceptance: Update tests/e2e/ and .agents/tests/e2e/ to resolve src/ imports, src/main.py, and src/frontend/dist.
  - Acceptance: Update README.md directory structure and run instructions (python src/main.py, src/frontend, src/backend) with zero ecoute/ references.
  - Acceptance: Run python scripts/run_tests.py and verify all syntax, backend, frontend-build, frontend, and e2e checks pass.
  - Acceptance: Register change in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
