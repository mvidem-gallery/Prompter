# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-055` [ready] (`backend/remote-cuda-dlls`): Install nvidia-cublas-cu12 and nvidia-cudnn-cu12 in Windows remote bootstrap and log HTTP 500 response detail
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Acceptance: In src/backend/providers/remote_whisper.py, update the remote auto-bootstrap command so on Windows (os.name == 'nt') it checks whether nvidia/cublas/bin and nvidia/cudnn/bin exist in the remote .venv site-packages, and if missing installs nvidia-cublas-cu12 and nvidia-cudnn-cu12 alongside fastapi/uvicorn/python-multipart/faster-whisper (fixing 'Library cublas64_12.dll is not found or cannot be loaded').
  - Acceptance: In RemoteWhisperTranscriber.get_transcription(), when httpx.HTTPStatusError is raised, include exc.response.text[:300] (if non-empty) in the logged error message so remote server error details are visible.
  - Acceptance: Add/update unit tests in tests/backend/test_providers.py verifying the CUDA DLL package bootstrap check and HTTPStatusError response detail logging; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
