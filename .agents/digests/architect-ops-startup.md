# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-056` [ready] (`architect-ops/remote-error-detail`): Return structured HTTP 500 error details and log tracebacks in scripts/remote_whisper_server.py /transcribe
  - Target / Integrate: `scripts/remote_whisper_server.py`
  - Acceptance: In scripts/remote_whisper_server.py /transcribe endpoint, catch unexpected exceptions (after HTTPException re-raise), log traceback via traceback.print_exc(), and raise HTTPException(status_code=500, detail=f'{type(exc).__name__}: {exc}') so clients see the exact failure reason.
  - Acceptance: Verify syntax/tests pass and register as Medium in .agents/architect-ops/changes.yaml, exiting with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
