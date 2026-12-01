# Prompt 0005: GitHub readiness
Status: done
Branch: prompt/0005-github-readiness
Opened: 2026-12-01

## Original prompt
Prepare this project for GitHub; make sure no confidential information, especially about the remote server, is
published. Human decisions: do part A (working-tree cleanup) now; keep the upstream ecoute history; keep `.agents/`
public; replace the human's commit email with the GitHub noreply address (history rewrite, part B, done later by the
human with commands Architect prepares).

## Plan
Scan findings (2026-12-01, read-only): HEAD has a personal remote path as a placeholder in
`src/frontend/src/components/SettingsModal.tsx`; `src/custom_speech_recognition/__init__.py` carries the upstream
library's public default Google key. History: `723b8be` tracked `config.json` (SSH user@host, remote dir), `sessions/`
and `dist/` (755 MB, one 309 MB file); removed in `17b8b21`.

1. frontend (trivial): generic placeholder in SettingsModal; no personal paths anywhere in frontend files.
2. architect-ops (medium):
   - `.gitignore`: `.env`, `.env.*` (keep `!.env.example`), `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, `config.json`
     and `sessions/` at any depth, `*.tsbuildinfo`, `dist/`, `.secrets-denylist`.
   - `scripts/check_secrets.py`: scans tracked files (`git ls-files`) for generic patterns (`user@<IPv4>`, public IPv4
     literals outside an allowlist, Windows/Unix home paths with a user name, OpenAI/Anthropic/GitHub/AWS key shapes,
     private key headers) plus exact strings from an optional git-ignored `.secrets-denylist` (one per line). Known
     public exceptions go in an allowlist in the script (the upstream SpeechRecognition default key). Exit 1 on hits.
     Optional `--history` mode scans every commit (for verifying the rewrite).
   - `tests/e2e/test_no_secrets.py` runs it on the tree.
   - README: "Configuration" section (config.json is local and ignored; SSH settings live there), note on the public
     upstream key, and how to run the scanner.
3. Architect: scrub personal paths from current `.agents/architect` records; review; close.
4. Part B (human, later): `git filter-repo` in a fresh clone removing `config.json`, `sessions/`, `dist/`, replacing
   sensitive strings and the author email with noreply; upstream ecoute commits stay.

## Summary
Generic SettingsModal placeholder (fe-0007); .gitignore covers secrets and local state, stdlib scanner scripts/check_secrets.py (tree and --history, masked output, local .secrets-denylist) with e2e tests and a README privacy section (ops-0004). Tree scan clean; backend 95, e2e 24 and frontend tests pass. Part B (history rewrite incl. noreply email, upstream ecoute history kept) is left to the human.
