# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-064` [ready] (`frontend/manual-prompt-profiles`): Streamline manual prompt profile creation in HeaderBar, SettingsModal, and PromptProfilesModal
  - Target / Integrate: `src/frontend/src/components/PromptProfilesModal.tsx`
  - Target / Integrate: `src/frontend/src/components/HeaderBar.tsx`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/components/PromptProfilesModal.tsx, accept optional initialMode?: 'manage' | 'create' and initialDraftPrompts?: { interview_system_prompt?: string; chat_system_prompt?: string }. When initialMode === 'create' on mount, immediately create and select a new custom profile draft (empty name, optional pre-filled prompts) and auto-focus the name input. Add inline validation requiring a non-empty trimmed profile name before saving or activating.
  - Acceptance: In src/frontend/src/components/HeaderBar.tsx, add an optional/required onCreatePromptProfile: () => void prop and include a '+ Створити профіль...' option (value='__create_new__') at the bottom of the prompt profile <select> dropdown; selecting it calls onCreatePromptProfile() without switching the active profile.
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx, add onCreatePromptProfileFromPrompts?: (prompts: { interview_system_prompt: string; chat_system_prompt: string }) => void and render a 'Зберегти як профіль' button in the Prompts section next to 'Профілі промптів'. Also sync draft.prompt_profiles, draft.active_prompt_profile_id, and active prompts when config updates while SettingsModal is open.
  - Acceptance: In src/frontend/src/App.tsx, wire promptProfilesInitialMode and promptProfilesDraftPrompts so HeaderBar's '+ Створити профіль...' opens PromptProfilesModal in 'create' mode, and SettingsModal's 'Зберегти як профіль' opens it in 'create' mode pre-filled with the current draft prompts.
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
