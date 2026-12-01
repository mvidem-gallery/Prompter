# Project plan: Prompter

Current step: 1 (Prompt 0001: repository hygiene)

## Product
Prompter is a Windows live-transcription and AI-response assistant. It captures the microphone ("You") and system
loopback ("Speaker"), transcribes both, and streams AI hints and chat (Gemini, OpenAI, Claude).

## Stack (existing, adopted as-is)
- Backend: Python 3.10+, FastAPI + uvicorn + websockets (`src/backend/server/`), PyAudioWPatch (WASAPI loopback),
  faster-whisper, google-genai, openai, anthropic. Config is a dataclass persisted to `config.json`, with secrets in
  the git-ignored `keys.py`.
- Frontend: React 18 + TypeScript + Tailwind + Vite + KaTeX (`src/frontend/`), hosted in a pywebview window started
  by `main.py`; legacy customtkinter UI in `ui/` and `src/ui/` (`--legacy-tk`).
- Packaging: PyInstaller onedir via `scripts/build_exe.py`, output in `dist/Prompter/` (build artifact, not tracked).
- Tests: Python unittest in `tests/backend`, `tests/frontend` and `tests/e2e`; `scripts/run_tests.py` adds syntax and
  TypeScript build checks.

## Ownership (trio.yaml)
- backend: `src/backend/**`, `tests/backend/**`, `custom_speech_recognition/**`, `requirements.txt`, `keys.py`
- frontend: `main.py`, `ui/**`, `src/ui/**`, `src/frontend/**`, `tests/frontend/**`
- architect-ops: `scripts/**`, `tests/e2e/**`, `.github/**`, `README.md`, `.gitignore`, and the untracked local
  artifacts `dist/**`, `sessions/**`, `config.json`, `.idea/**`

## Steps
1. Prompt 0001: repository hygiene. Untrack `dist/`, `sessions/`, `config.json` and `.idea/`; ignore them in the root
   `.gitignore` (anchored `/dist/` so that `src/frontend/dist` is unaffected); exclude `.agents` from the
   `scripts/run_tests.py` syntax walk and from the Vite watcher. Back up the local files before merging into `dev`
   and have the human restore them afterwards.
2. Further feature prompts as the human requests them.
