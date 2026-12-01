# Prompt 0006: README user guide
Status: done
Branch: prompt/0006-readme-user-guide
Opened: 2026-12-01

## Original prompt
Remake README.md as a user guide for the program; remove the false sponsorship/funding information and the remote
server's hardware specs (RTX 3090)

## Plan
Approved by the human ("go"). Open questions defaulted to Architect's recommendations:
- Remove "RTX 3090" from the UI label too (SettingsModal.tsx, frontend) and the docstring of
  scripts/remote_whisper_server.py (ops).
- Clone URL: no fork URL given, so use a generic `<repository-url>` placeholder, not upstream SevaSk.

Workstreams:
1. architect-ops: rewrite README.md as a user guide (what it is + demo, requirements, install/first run, using the app,
   optional remote GPU STT, building the exe, configuration and privacy, troubleshooting/limitations, license, short
   developer section). Drop the Recall.ai sponsorship, every hardware model mention, and the internal folder tree.
   Fix the remote_whisper_server.py docstring.
2. frontend: relabel "Remote GPU (SSH / RTX 3090)" to "Remote GPU (SSH)" in SettingsModal.tsx; update tests if any
   assert the label.

## Summary
ops-0005: README.md rewritten as a user guide (UI walkthrough from the components); Recall.ai sponsorship, GPU-model
mentions and the folder tree removed; clone URL is a placeholder; remote_whisper_server.py docstring generic.
fe-0008: Settings label now "Remote GPU (SSH)". Backend test fixtures still use rtx3090 sample strings (not user-facing).
