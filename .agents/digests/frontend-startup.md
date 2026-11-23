# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-061` [ready] (`frontend/prompt-profiles`): Add PromptProfilesModal, HeaderBar quick profile switcher, and SettingsModal link for prompt templates & custom profiles
  - Target / Integrate: `src/frontend/src/types/api.ts`
  - Target / Integrate: `src/frontend/src/components/PromptProfilesModal.tsx`
  - Target / Integrate: `src/frontend/src/components/HeaderBar.tsx`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/types/api.ts, add PromptProfile interface ({ id: string; name: string; description: string; interview_system_prompt: string; chat_system_prompt: string; is_builtin: boolean }) and add active_prompt_profile_id: string and prompt_profiles: PromptProfile[] to AppConfig.
  - Acceptance: Create src/frontend/src/components/PromptProfilesModal.tsx: a clean, easy-to-use modal for managing AI-responder prompt profiles with a profile list (built-in 'Технічна співбесіда', 'Студент / Навчання', and custom profiles), '+ Новий профіль' button (creating a custom profile from scratch or cloning an existing template), fields for name, description, live-responder instructions (interview_system_prompt), and chat instructions (chat_system_prompt), plus Activate/Save, Reset to Default (for built-in profiles), and Delete (for custom profiles) actions.
  - Acceptance: In src/frontend/src/components/HeaderBar.tsx and App.tsx, add a quick Prompt Profile switcher dropdown (next to the model switcher) to switch active_prompt_profile_id in one click via apiClient.updateConfig, plus a button to open PromptProfilesModal.
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx, display the active profile indicator and a button to open PromptProfilesModal alongside the prompt textareas (keeping them synced).
  - Acceptance: Update/add unit checks in tests/frontend/test_react_and_main.py; verify npm --prefix src/frontend run build and python -m unittest discover -s tests/frontend pass.
  - Acceptance: Register as Big in .agents/frontend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
