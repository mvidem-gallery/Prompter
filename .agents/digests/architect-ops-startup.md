# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-038` [ready] (`architect-ops/remote-whisper-server`): Create scripts/remote_whisper_server.py (with --model-dir) and document RTX 3090 setup in README.md
  - Target / Integrate: `scripts/remote_whisper_server.py`
  - Target / Integrate: `README.md`
  - Acceptance: Create standalone scripts/remote_whisper_server.py using FastAPI + uvicorn + faster-whisper (CUDA float16 auto-detection) with CLI flags: --host (default 127.0.0.1), --port (default 8765), --model (default large-v3-turbo), --project-dir (optional base directory on 3090 PC, falls back to PROMPTER_REMOTE_DIR, defaulting models to <project-dir>/models and HF_HOME to <project-dir>/.cache/huggingface), --model-dir (optional explicit override, falls back to PROMPTER_MODEL_DIR env var, passed to WhisperModel(..., download_root=...)), --device (auto), --compute-type (auto), --api-key (optional, falls back to PROMPTER_REMOTE_STT_TOKEN).
  - Acceptance: Expose GET /health (returning status, model, device, compute_type, cuda_available, gpu_name, model_dir) and POST /transcribe (multipart file + language, initial_prompt, beam_size, vad_filter; optional Bearer auth; returning text, elapsed_seconds, model).
  - Acceptance: Document RTX 3090 remote setup in README.md (dependencies, custom --model-dir usage, manual ssh -N -L command, and Auto-SSH tunnel settings).
  - Acceptance: Verify syntax/import check via python -m py_compile scripts/remote_whisper_server.py and register in .agents/architect-ops/changes.yaml, exiting with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
