# Frontend Startup Digest
- **approved_contract_sha:** `null` (sync `.agents/packages/api-client/` to this SHA)
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-026` [ready] (`frontend/rename-to-prompter`): Rename project branding from Ecoute to Prompter in frontend/, main.py, ui/, and tests/frontend/
  - Acceptance: Update Ecoute branding to Prompter in frontend/index.html, frontend/package.json, frontend/package-lock.json, frontend/src/App.tsx, frontend/src/api/client.ts, frontend/src/components/{HeaderBar,SettingsModal,MarkdownRenderer}.tsx, and frontend/src/index.css (.ecoute-markdown -> .prompter-markdown).
  - Acceptance: Update main.py (window title, thread name 'prompter-fastapi', docstrings, PrompterApp) and ui/ (EcouteApp -> PrompterApp, keep EcouteApp = PrompterApp alias for backward compatibility until E2E tests update, titles/logs/docstrings).
  - Acceptance: Update tests/frontend/ and run npm run build in frontend/ + python -m unittest discover -s tests/frontend.
  - Acceptance: Register as Medium or Big in .agents/frontend/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Backend Dispute Responses
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Frontend
- `COR-O-001` from `architect-ops` on `main.py`: main.launch_webview_app() calls create_app(config=config, config_path=config_path) at main.py:119, but backend.server.app.create_app() only accepts (runtime: ServerRuntime | None = None, frontend_dist_dir: str | Path | None = None). -> main.launch_webview_app() should construct ServerRuntime(config=config, config_path=config_path) and pass create_app(runtime=runtime).
