# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-062` [ready] (`frontend/toolbar-quick-settings`): Add quick Profile, SSH connection, STT mode, and Transcript Context controls to ActionToolbar with SettingsModal section deep-linking
  - Target / Integrate: `src/frontend/src/components/ActionToolbar.tsx`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/components/ActionToolbar.tsx, add compact, clearly styled quick-access controls for: (1) Profile settings (compact prompt profile <select> + button to open PromptProfilesModal), (2) SSH connection settings (button showing SSH status e.g. 'SSH: Увімк.' when remote + remote_ssh_enabled else 'SSH: Вимк.', opening SettingsModal scrolled to the SSH/Remote section), (3) STT mode indicator button (e.g. 'STT: Local/Remote/Gemini/OpenAI', opening SettingsModal to transcription section), and (4) Transcript Context toggle ('Контекст: Увімк./Вимк.') wired to config.include_transcript_context.
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx, accept optional initialSection?: 'transcription' | 'ssh' | 'audio' | 'prompts' and scroll smoothly to the corresponding section on open (with a brief visual highlight).
  - Acceptance: In src/frontend/src/App.tsx, wire the new ActionToolbar props (promptProfiles, activePromptProfileId, onSelectPromptProfile, onOpenPromptProfiles, transcriptionMode, sshEnabled, includeTranscriptContext, onToggleTranscriptContext, onOpenSshSettings, onOpenSttSettings) and pass settingsSection into SettingsModal.
  - Acceptance: Update/add unit checks in tests/frontend/test_react_and_main.py; verify npm --prefix src/frontend run build and python -m unittest discover -s tests/frontend pass.
  - Acceptance: Register as Medium in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
