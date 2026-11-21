# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-037` [ready] (`frontend/remote-whisper-stt`): Add Remote GPU (SSH / RTX 3090) STT mode, settings fields, and connection test UI in SettingsModal
  - Target / Integrate: `src/frontend/src/types/api.ts`
  - Target / Integrate: `src/frontend/src/api/client.ts`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: Extend AppConfig in src/frontend/src/types/api.ts with remote_whisper_url, remote_whisper_model, remote_whisper_api_key, remote_ssh_enabled, remote_ssh_host, remote_ssh_port, remote_ssh_local_port, remote_ssh_remote_port, plus RemoteWhisperTestResult interface.
  - Acceptance: Add testRemoteTranscriber(payload?) in src/frontend/src/api/client.ts calling POST /api/transcriber/test-remote.
  - Acceptance: Update src/frontend/src/components/SettingsModal.tsx: add 'Remote GPU (SSH / RTX 3090)' (value='remote') to Режим STT select; when 'remote' is selected, show Server URL, Remote Whisper Model (presets large-v3-turbo, large-v3, distil-large-v3, medium, small + custom input), optional API token, Auto-SSH Tunnel toggle + SSH Host/Port/LocalPort/RemotePort inputs, and a 'Перевірити з'єднання' button displaying GPU/model/latency or error.
  - Acceptance: Run npm run build in src/frontend/ and python -m unittest discover -s tests/frontend (updating/adding tests); register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
