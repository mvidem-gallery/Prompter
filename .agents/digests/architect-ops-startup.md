# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-032` [ready] (`architect-ops/move-main-to-root`): Update scripts/run_tests.py, E2E tests, and README.md for root main.py and verify full suite [waiting on: T-031]
  - Acceptance: Update scripts/run_tests.py to include root main.py in syntax checks and update any src/main.py references in tests/e2e/, .agents/tests/e2e/, and README.md to main.py (python main.py).
  - Acceptance: Run python scripts/run_tests.py and python -m unittest discover -s .agents/tests/e2e -p 'test_*.py' and verify all suites pass.
  - Acceptance: Register change in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
