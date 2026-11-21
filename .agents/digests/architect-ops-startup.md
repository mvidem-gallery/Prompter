# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-049` [ready] (`architect-ops/windows-exe-build`): Add scripts/build_exe.py (PyInstaller --onedir Prompter.exe + optional Desktop shortcut) and update README.md [waiting on: T-047, T-048]
  - Target / Integrate: `scripts/build_exe.py`
  - Target / Integrate: `README.md`
  - Acceptance: Install pyinstaller in the active Python environment (.venv) as approved by the human.
  - Acceptance: Create scripts/build_exe.py that: (1) builds src/frontend (npm --prefix src/frontend run build) unless --skip-frontend-build is passed; (2) runs PyInstaller (--noconfirm, --clean, --windowed, --onedir by default with optional --onefile, --name Prompter, --paths src, --add-data src/frontend/dist;frontend/dist, and required hidden-imports for uvicorn/fastapi/webview/backend/providers); (3) supports --shortcut to create a Windows Desktop .lnk shortcut pointing to dist/Prompter/Prompter.exe; and (4) writes build/workpath/specpath to a temp directory or cleans build/ and *.spec so git status stays clean.
  - Acceptance: Update README.md with instructions for building Prompter.exe via python scripts/build_exe.py (and --shortcut).
  - Acceptance: Run python scripts/build_exe.py to verify dist/Prompter/Prompter.exe builds cleanly without errors, then clean temporary build artifacts (keep git status clean — do NOT commit dist/ or build/ or *.spec).
  - Acceptance: Register as Medium in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
