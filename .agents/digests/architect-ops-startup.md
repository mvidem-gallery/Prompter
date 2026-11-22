# Architect-Ops Startup Digest
- **approved_contract_sha:** `null`

## Assigned Tasks
- `T-052` [ready] (`architect-ops/exe-bundle-remote-script`): Bundle remote_whisper_server.py and copy config.json/keys.py into dist/Prompter in scripts/build_exe.py
  - Target / Integrate: `scripts/build_exe.py`
  - Acceptance: In scripts/build_exe.py, bundle scripts/remote_whisper_server.py as PyInstaller --add-data (<repo_root>/scripts/remote_whisper_server.py;scripts) so frozen Prompter.exe can auto-deploy it to the remote PC.
  - Acceptance: In scripts/build_exe.py, after building dist/Prompter/ (--onedir), copy config.json and keys.py from repo root into dist/Prompter/ if they exist on disk, so Prompter.exe immediately picks up the user's configuration.
  - Acceptance: Run python scripts/build_exe.py --skip-frontend-build to verify dist/Prompter/Prompter.exe builds cleanly and dist/Prompter/ contains config.json/keys.py (if present) and bundled scripts/remote_whisper_server.py; clean temporary build/spec artifacts so git status remains clean.
  - Acceptance: Register as Medium in .agents/architect-ops/changes.yaml and exit with DONE or AWAITING_REVIEW.
- `T-053` [ready] (`architect-ops/remote-exit-on-disconnect`): Add --exit-on-disconnect stdin-EOF watchdog to scripts/remote_whisper_server.py for automatic GPU/process cleanup [waiting on: T-052]
  - Target / Integrate: `scripts/remote_whisper_server.py`
  - Acceptance: In scripts/remote_whisper_server.py, add --exit-on-disconnect CLI flag (default False so manual runs stay alive).
  - Acceptance: When --exit-on-disconnect is passed, start a daemon watchdog thread that reads sys.stdin (e.g. sys.stdin.buffer.read(1) / sys.stdin.read(1)) until EOF or OSError/ValueError; when stdin closes (SSH disconnected or client exited), clear the loaded Whisper model from state, run gc.collect() (and torch.cuda.empty_cache() if torch is loaded), signal server.should_exit = True (with a short grace period fallback os._exit(0)), so all GPU VRAM and server processes are released immediately.
  - Acceptance: Verify syntax/existing tests pass and register as Medium in .agents/architect-ops/changes.yaml, exiting with DONE or AWAITING_REVIEW.

## Active Architect Rulings
- None

## Correction Requests Targeting Architect-Ops
- None
