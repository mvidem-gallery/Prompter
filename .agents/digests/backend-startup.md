# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-042` [ready] (`backend/transcript-50pct-overlap`): Add 50% sliding-window audio overlap and word-level text stitching in AudioTranscriber
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `src/backend/audio/transcriber.py`
  - Target / Integrate: `tests/backend/test_audio.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Acceptance: Add phrase_overlap_ratio: float = 0.5 (clamped to [0.0, 0.75]) to AppConfig in src/backend/core/config.py and ConfigUpdateRequest in src/backend/server/schemas.py.
  - Acceptance: In src/backend/audio/transcriber.py (AudioTranscriber), when len(last_sample) >= max_bytes (max_phrase_seconds roll-over, NOT silence timeout), retain the trailing phrase_overlap_ratio (50%) of last_sample aligned to frame_size (sample_width * channels) instead of resetting to empty bytes, and track the previous chunk's recognized text per source.
  - Acceptance: Add a clean word-level suffix/prefix overlap stitching helper (e.g., stitch_overlapping_text(prev_text, new_text)) in src/backend/audio/transcriber.py so the overlapping 50% prefix in the new transcription is deduplicated against the previous chunk's tail without repeating words, while preserving any refined boundary continuation.
  - Acceptance: Add unit tests in tests/backend/test_audio.py and tests/backend/test_core.py verifying frame-aligned 50% audio retention on max_bytes rollover, overlap text deduplication/stitching, and phrase_overlap_ratio clamping/serialization; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Medium or Big in .agents/backend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
