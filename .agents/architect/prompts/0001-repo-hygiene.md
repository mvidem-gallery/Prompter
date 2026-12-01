# Prompt 0001: Repository hygiene
Status: done
Branch: prompt/0001-repo-hygiene
Opened: 2026-12-01

## Original prompt
Untrack dist/, sessions/, config.json and .idea/ (and gitignore them); keep .agents/ out of vite.config.ts and
scripts/run_tests.py.

## Plan
1. architect-ops: `git rm --cached` dist/, sessions/, config.json, .idea/; add `/dist/`, `/sessions/`, `/config.json`,
   `.idea/` and `.agents/wt/` to the root .gitignore; add ".agents" to EXCLUDED_DIRS in scripts/run_tests.py.
2. frontend: `server.watch.ignored: ['**/.agents/**']` in src/frontend/vite.config.ts.
3. Before close-prompt: Architect backs up config.json, sessions/ and .idea/ to .agents/runtime/backup/; the human
   restores them after the merge into dev (the merge deletes untracked-now files from the root checkout).

## Summary
Untracked dist/ (PyInstaller build, 4657 files), sessions/, config.json and .idea/, and ignored them, plus .agents/wt/,
in the root .gitignore (anchored, so src/frontend/dist is unaffected). Excluded .agents from the scripts/run_tests.py
syntax walk (ops-0001, big, reviewed-ok) and from the Vite dev-server watcher (fe-0001, medium, reviewed-ok).
run_tests.py passes in full at 11c4f1c: syntax, backend, frontend-build, frontend and e2e.
