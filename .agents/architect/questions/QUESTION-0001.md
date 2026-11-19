# QUESTION-0001: Ownership of `tests/e2e/` vs `.agents/tests/e2e/` & `.antigravity/trio.yaml` Sync

- **Source:** `architect-ops` (`draft-t006-tests-e2e-ownership.md`) and `backend` (`COR-001`)
- **Status:** Answered (2026-11-20)
- **Decision:** 1) Grant `tests/e2e/**` to `architect_ops`. 2) Update `.antigravity/trio.yaml` to remove the 5 deleted root modules and switch `commands.backend_test`, `commands.frontend_test`, and `commands.e2e_test` to `unittest` (requires human edit because `.antigravity/trio.yaml` is protected from agent edits).

## Context
1. `architect-ops` implemented E2E smoke tests and fixtures in `.agents/tests/e2e/` (`test_pipeline_smoke.py`, `fixtures/sample_session.json`) and updated `scripts/run_tests.py` so all 4 suites pass (`syntax`, `backend`, `frontend`, `e2e`). Writing to `tests/e2e/` was blocked by `.antigravity/trio.yaml` ownership.
2. `backend` removed the 5 deprecated root modules (`AppLogger.py`, `AudioRecorder.py`, `AudioTranscriber.py`, `TranscriberModels.py`, `GeminiResponder.py`) and logged `COR-001` requesting `.antigravity/trio.yaml` be updated to remove those paths and switch `commands.backend_test` / `commands.frontend_test` to `unittest`.

## Question
1. Should we keep E2E tests solely in `.agents/tests/e2e/` (Trio v3.2 default), or also grant `tests/e2e/**` to `architect_ops` in `.antigravity/trio.yaml`?
2. Would you like `.antigravity/trio.yaml` updated accordingly (removing the 5 deleted root modules and updating `backend_test` / `frontend_test` / `e2e_test` commands)?
