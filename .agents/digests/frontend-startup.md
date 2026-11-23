# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-063` [ready] (`frontend/header-stt-button`): Revert ActionToolbar quick-settings additions from T-062 and move the STT button into HeaderBar
  - Target / Integrate: `src/frontend/src/components/ActionToolbar.tsx`
  - Target / Integrate: `src/frontend/src/components/HeaderBar.tsx`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/components/ActionToolbar.tsx, remove the Profile switcher, Профілі, SSH, STT, and Контекст controls added in T-062 and restore ActionToolbarProps and layout to its pre-T-062 state (Почати запис, Мікрофон, Live, Транскрипт, MD, JSON, Очистити).
  - Acceptance: In src/frontend/src/components/HeaderBar.tsx, add transcriptionMode: string and onOpenSttSettings: () => void props and render a compact STT button (AudioLines icon + 'STT: Local/Remote/Gemini/OpenAI') in the top bar next to the profile/model controls.
  - Acceptance: In src/frontend/src/App.tsx, remove the extra ActionToolbar props from T-062 and pass transcriptionMode={config?.transcription_mode ?? 'local'} and onOpenSttSettings={() => openSettingsSection('transcription')} into HeaderBar (keeping SettingsModal initialSection deep-linking).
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
