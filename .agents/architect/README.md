# Architect

Project architecture, stack, and precedents.

## Approved Redesign Architecture (2026-11-20)

### Tech Stack
- **Runtime:** Python 3.10+
- **Desktop UI:** `customtkinter` (native desktop, Windows WASAPI loopback via `PyAudioWPatch`)
- **Audio & Transcription:** `PyAudioWPatch`, `faster-whisper`, `google-genai` (Gemini), `openai`
- **Tests:** `unittest` (compatible with `pytest`) in `tests/backend/`, `tests/frontend/`, `tests/e2e/`

### Folder Structure & Ownership
- `backend/` (`backend`):
  - `backend/core/`: `config.py` (dataclass settings + JSON persistence + key loading), `events.py` (thread-safe `EventBus` & `AppState` / `StatusStore`), `logging.py` (structured logger emitting to `EventBus`)
  - `backend/audio/`: `devices.py` (loopback & mic device discovery), `recorder.py` (`PyAudioWPatch` recorder), `transcriber.py` (phrase segmentation, energy gating, queue worker)
  - `backend/providers/`: `base.py` (`TranscriberProvider` & `ResponderProvider` protocols), `whisper_local.py`, `gemini.py` (transcription + streaming responder), `openai_whisper.py`
  - `backend/session/`: `store.py` (transcript + Q&A history), `exporter.py` (Markdown/JSON export)
  - `tests/backend/`: unit tests with mocked audio/API clients
- `ui/` & `main.py` (`frontend`):
  - `ui/theme.py`: centralized colors, typography, spacing, status styles
  - `ui/components/`: `header.py`, `toolbar.py`, `transcript_pane.py`, `response_pane.py`, `settings_modal.py`, `log_drawer.py`
  - `ui/app.py`: thin `EcouteApp` controller subscribing to `backend` events via thread-safe queue
  - `main.py`: thin CLI/app entrypoint
  - `tests/frontend/`: UI state & component tests
- `scripts/`, `README.md`, `.agents/tests/e2e/` (`architect-ops`):
  - `scripts/`: test & dev runner helpers
  - `README.md`: updated architecture & usage docs

### Migration Precedent
- While `T-001` (`backend/`) is in progress, keep root legacy modules functional so `main.py` is not broken before `ui/app.py` wires to `backend/`.
- Root legacy modules (`AppLogger.py`, `AudioRecorder.py`, `AudioTranscriber.py`, `TranscriberModels.py`, `GeminiResponder.py`) and unused assets (`tiny.en.pt`) will be removed in the cleanup phase after `ui/app.py` is wired and verified.

## Approved AI Chat, Formula Rendering & Gemini-Style UI Upgrade (2026-11-20)

### Human-Approved Additions
- **New Dependencies (`requirements.txt`):** `matplotlib`, `pillow` (used via `matplotlib.mathtext` for local, high-DPI dark-mode LaTeX formula rendering to `CTkImage` without external LaTeX or WebView).
- **Visual Preference:** The AI chat interface must look and feel like **Gemini Chat** (clean dark surface hierarchy, pill-shaped/rounded composer bar with inline action chips & send/stop button, Gemini sparkle/assistant badge with left-aligned rich responses, right-aligned compact user prompt bubbles, code blocks with copy action, inline & block rendered math formulas, and subtle streaming indicator).
- **Operational Scope:**
  - Multi-turn interactive AI chat with streaming, cancellation, regeneration, and optional live transcript context injection.
  - Complex LaTeX formula rendering (`$...$`, `$$...$$`, `\[...\]`) directly inside the chat feed.
  - Modern desktop app shell with rich instrument controls (audio source & mic toggle, live audio activity indicator, model/mode quick switcher, transcript search/filter, quick prompt chips, session export including chat history).

## Unified Single-Window Chat, Expanded Gemini Models & Per-Widget Scaling (2026-11-20)
- **Unified Conversation Window:** Remove the separate `Chat` / `Live-підказка` tab split (`ResponsePane`) so voice-recognized questions (`TOPIC_TRANSCRIPT`), live AI hints (`TOPIC_RESPONSE`), and typed chat messages (`TOPIC_CHAT`) all render in one unified `ChatPane` feed (with optional collapsible `TranscriptPane`).
- **Expanded Gemini Model Catalog:** Curated `AVAILABLE_GEMINI_MODELS` and `AVAILABLE_GEMINI_TRANSCRIBER_MODELS` in `backend/core/config.py`, `active_responder_model` in `AppConfig`, dropdown + custom model entry in `SettingsModal`, and quick model switcher in the main window.
- **Per-Widget Scaling:** `widget_scales: dict[str, float]` (`header`, `toolbar`, `transcript`, `chat`, `composer`, `logs`; `0.75`–`1.60`) persisted in `AppConfig`, with `set_scale(scale)` on every main-window widget and an interactive Widget Scale control panel.

## Human-Readable Formulas, Cursor Drag Splitters & Hidden Logs (2026-11-20)
- **Human-Readable Formulas:** `FormulaRenderer` normalizes `amsmath` macros (`\text{...}` → `\mathrm{...}`, `\textbf`, `\textit`, `\dfrac`, `\implies`, `\iff`, `\to`, etc.) before `matplotlib.mathtext` rendering, and `format_fallback()` humanizes LaTeX to Unicode instead of showing raw `$...$` syntax.
- **Cursor-Based Boundary Resizing:** Interactive `SplitterHandle` sashes (`sb_h_double_arrow` / `sb_v_double_arrow`) between `TranscriptPane` ↔ `ChatPane`, `ChatPane` ↔ `ChatComposer`, and workspace ↔ `LogDrawer`, persisted via `AppConfig.layout_ratios`.
- **Logs Hidden by Default:** `LogDrawer` calls `grid_remove()` at startup so it remains completely hidden until toggled on.

## React + TypeScript + FastAPI/WebSocket + pywebview UI Upgrade (2026-11-20)
- **Human-Approved Stack Additions:**
  - Python (`requirements.txt`): `fastapi`, `uvicorn`, `websockets`, `pywebview` (plus `httpx` if needed for FastAPI `TestClient`).
  - Frontend (`frontend/`): Vite + React + TypeScript + Tailwind CSS + `lucide-react` + `react-markdown` + `remark-math` + `rehype-katex` + `katex` + syntax highlighting.
- **Architecture:**
  - `backend/server/` exposes a local FastAPI REST + `/ws` WebSocket bridge over `EventBus`, `AppConfig`, `SessionStore`, `AudioRecorder`, `AudioTranscriber`, and `GeminiResponder`, and serves `frontend/dist` when built.
  - `.agents/contracts/openapi.yaml` defines the REST/WebSocket contract between `backend` and `frontend`.
  - `main.py` launches the FastAPI + `pywebview` desktop window by default, retaining a `--legacy-tk` CLI flag for fallback to `ui/app.py` during the transition.

## Repository Consolidation & `src/` Layout (2026-11-20)
- **Single Root (`Prompter/`):** Consolidated git and Trio root directly in `Prompter/` (eliminating `ecoute/`).
- **Application Code (`src/`):** All runtime code lives under `src/` (`src/main.py`, `src/backend/`, `src/frontend/`, `src/ui/`, `src/custom_speech_recognition/`), while `tests/`, `scripts/`, `README.md`, `requirements.txt`, and `.agents/` remain at repo root.
- **Import Resolution:** `src/main.py` and `tests/*` / `scripts/run_tests.py` ensure `src/` is on `sys.path` so `backend.*`, `ui.*`, and `custom_speech_recognition.*` resolve cleanly from repo root.

## Remote GPU STT over SSH (RTX 3090) (2026-11-21)
- **Remote GPU Worker (`scripts/remote_whisper_server.py`):** Standalone FastAPI + `faster-whisper` (CUDA `float16`) server run on the RTX 3090 PC with `--model-dir` / `PROMPTER_MODEL_DIR` (`download_root` for model weights in a user-specified directory). Exposes `GET /health` and `POST /transcribe` with optional Bearer token auth.
- **Backend Provider (`src/backend/providers/remote_whisper.py`):** `RemoteWhisperTranscriber` implements `TranscriberProvider` using `httpx.Client` connection pooling and optional managed `ssh -N -L` tunnel subprocess (`remote_ssh_enabled`, `remote_ssh_host`, `remote_ssh_port`, `remote_ssh_local_port`, `remote_ssh_remote_port`), registered as `mode == "remote"` in `create_transcriber()`.
- **Server & UI:** `AppConfig` + `ConfigUpdateRequest` + `POST /api/transcriber/test-remote` in `src/backend/server/`, and `remote` STT mode + SSH/URL/test-connection controls in `src/frontend/src/components/SettingsModal.tsx`.

## Post-Merge Reminder Rule
- Because `src/frontend/dist/` is gitignored, whenever a prompt modifies `src/frontend/`, Architect must always remind the human to run `npm --prefix src/frontend run build` on `main` immediately after `git merge --no-ff <prompt_branch>`.

## Transcript Buffer, Cursor Send-Selected & Live Lever (2026-11-21)
- **Default Behavior (`auto_respond = False`):** `AppConfig.auto_respond` defaults to `False` so incoming speech does not auto-trigger AI replies unless the **Live** lever is enabled.
- **Renewed Message Buffer & Cursor Selection (`src/frontend/src/components/TranscriptPane.tsx`):** Accumulates incoming transcript text into a single renewed message card with a **Надіслати** (**Send**) button (and **Очистити**), plus a floating **Надіслати виділене** button positioned near the cursor when any transcript text is selected.
- **Live Lever (`src/frontend/src/components/ActionToolbar.tsx`):** Toggle switch wired to `config.auto_respond` (`Live: Увімк.` / `Live: Вимк.`) for immediate auto-send behavior.

## Prompt Profiles & Templates (2026-11-23)
- **Built-in Templates & Custom Profiles (`src/backend/core/config.py`):** `AppConfig` stores `active_prompt_profile_id` and `prompt_profiles`, guaranteeing built-in `technical-interview` (**Технічна співбесіда**) and `student` (**Студент / Навчання**) templates while supporting user-created custom profiles.
- **Live Responder Sync (`src/backend/server/app.py`):** `ServerRuntime.update_config()` syncs `interview_system_prompt`, `chat_system_prompt`, and `self.responder` immediately when switching or updating profiles.
- **UI Controls (`src/frontend/src/components/PromptProfilesModal.tsx`, `HeaderBar.tsx`, `SettingsModal.tsx`):** Quick profile switcher in `HeaderBar` and full `PromptProfilesModal` for creating, editing, activating, resetting, and deleting profiles.
