# Architect README

Writer: Architect only. Short and current; reasoning goes in `notes/`.

## Shared facts
- The full plan is in `notes/plan.md`.
- The product predates Trio 4. Its history up to `723b8be` was built by an earlier "Antigravity" agent trio (tasks
  T-001..T-066), whose records were removed in `723b8be`. That code on `main` is the authoritative baseline.
- Last features before Trio 4: prompt profiles (backend `AppConfig`/`ServerRuntime` + `PromptProfilesModal` and the
  HeaderBar switcher), API-key management + `ClaudeResponder` provider, the STT button moved to HeaderBar, and stable
  keyed transcript chunks.
- Local-only runtime files are git-ignored and never tracked: `config.json`, `sessions/`, `dist/`, `.idea/`, `keys.py`.
- `src/frontend/dist` is ignored by `src/frontend/.gitignore`; the backend serves it, and the frontend tests require it to
  exist (the test command builds first).
- The human is on Windows; their interactive shell is PowerShell 5.1 (no `&&`). Give `!` commands that work there,
  or use `python -c`.

## Human overrides (reconciled)
- `29be618` LICENSE: keep the SevaSk copyright line and add mvidem-gallery.
- `aa032dc`, `72d6292` trio.yaml: architect-ops owns the hygiene paths; the frontend test command is
  `npm ci && build && unittest`.
