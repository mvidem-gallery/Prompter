# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-001` [ready] (`backend/core-and-providers`): Build modular backend/ package (core, audio, providers, session) and unit tests
  - Acceptance: Create backend/core/{config,events,logging}.py replacing global AppLogger state with thread-safe EventBus and dataclass AppConfig with JSON persistence.
  - Acceptance: Create backend/providers/{base,whisper_local,gemini,openai_whisper}.py with TranscriberProvider and ResponderProvider protocols, including streaming response support in Gemini.
  - Acceptance: Create backend/audio/{devices,recorder,transcriber}.py and backend/session/{store,exporter}.py.
  - Acceptance: Keep existing root modules working until frontend migration completes.
  - Acceptance: Add unit tests in tests/backend/ (using unittest with mocked audio/API clients) and verify all pass.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
