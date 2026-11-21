# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-043` [ready] (`backend/pipeline-improvements`): Add POST /api/transcript/clear, in-place phrase updates (is_new_phrase), local Whisper anti-hallucination filter, and remote beam_size=1
  - Target / Integrate: `src/backend/audio/transcriber.py`
  - Target / Integrate: `src/backend/session/store.py`
  - Target / Integrate: `src/backend/core/events.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `src/backend/providers/whisper_local.py`
  - Target / Integrate: `src/backend/providers/remote_whisper.py`
  - Target / Integrate: `tests/backend/test_audio.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Acceptance: In src/backend/audio/transcriber.py, include 'is_new_phrase': bool(self.audio_sources[who]['new_phrase']) in TOPIC_TRANSCRIPT entries; in src/backend/session/store.py add clear_transcripts() and replace_last: bool = False support on add_transcript() (replacing the last entry if speaker matches, else appending); in src/backend/server/app.py _on_transcript_event(), pass replace_last=(not entry.get('is_new_phrase', True)).
  - Acceptance: Add clear_transcript() in ServerRuntime + POST /api/transcript/clear in src/backend/server/app.py (clearing transcriber.clear_transcript_data() and session_store.clear_transcripts(), and publishing TOPIC_SESSION {'type': 'transcript_cleared'}).
  - Acceptance: In src/backend/providers/whisper_local.py, apply the same anti-hallucination filtering (no_speech_threshold=0.5, log_prob_threshold=-1.0, compression_ratio_threshold=2.2, vad_parameters={'min_silence_duration_ms': 500, 'threshold': 0.5}, and drop segments with no_speech_prob > 0.55 or avg_logprob < -1.0).
  - Acceptance: In src/backend/providers/remote_whisper.py, change default beam_size from 5 to 1 for faster inference and fewer hallucinations.
  - Acceptance: Add/update unit tests in tests/backend/ covering POST /api/transcript/clear, in-place phrase update, and local Whisper segment filtering; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
