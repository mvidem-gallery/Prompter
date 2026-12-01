# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-066` [ready] (`frontend/api-keys-and-claude-responder`): Add API keys management section and Claude responder option in SettingsModal and App
  - Target / Integrate: `src/frontend/src/types/api.ts`
  - Target / Integrate: `src/frontend/src/App.tsx`
  - Target / Integrate: `src/frontend/src/components/SettingsModal.tsx`
  - Target / Integrate: `tests/frontend/test_react_and_main.py`
  - Acceptance: In src/frontend/src/types/api.ts, extend AppConfig with gemini_api_key: string, openai_api_key: string, anthropic_api_key: string, responder_provider: 'gemini' | 'claude' | string, and claude_responder_models: string[]; extend AppStateResponse with available_claude_models?: string[] and export AVAILABLE_CLAUDE_MODELS fallback list.
  - Acceptance: In src/frontend/src/App.tsx, track availableClaudeModels from state.available_claude_models, pass the active provider's model list (Claude models when config.responder_provider === 'claude', else Gemini models) to HeaderBar, and pass availableClaudeModels to SettingsModal.
  - Acceptance: In src/frontend/src/components/SettingsModal.tsx, add: (1) an 'API-ключі (AI моделі)' section with password inputs and show/hide eye toggles for Gemini API Key (gemini_api_key), Anthropic / Claude API Key (anthropic_api_key), and OpenAI API Key (openai_api_key) with a hint that blank values fall back to keys.py / environment variables; and (2) a 'Провайдер AI-відповідей' selector ('Gemini' vs 'Claude') in the Responder Model section that switches the model dropdown & custom model input between Gemini and Claude models (and updates active_responder_model to a valid model of the chosen provider if needed).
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
