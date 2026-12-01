# 🎧 Prompter

Prompter is a live transcription and AI response assistant for Windows that captures both your microphone input (**You**) and system speaker output (**Speaker**) in real time.

## Sponsored By: Recall.ai - Meeting Transcription API

If you’re working with speech detection or transcription for meetings, consider checking out [Recall.ai](https://www.recall.ai/product/meeting-transcription-api/?utm_source=github&utm_medium=sponsorship&utm_campaign=sevask-ecoute), an API that works with Zoom, Google Meet, Microsoft Teams, and more. Recall.ai diarizes by pulling the speaker data and separate audio streams from the meeting platforms, which means 100% accurate speaker diarization with actual speaker names and speaker emails.

## 📖 Demo

https://github.com/user-attachments/assets/5616421f-838d-439f-8b15-0df7b8d33459

---

## 🏗️ Architecture

Prompter is structured around a modular separation between audio/transcription/AI services + FastAPI/WebSocket bridge (`src/backend/`), the React + TypeScript + KaTeX desktop UI (`src/frontend/` + root `main.py` via `pywebview`), and developer tooling (`scripts/`):

- **Runtime:** Python 3.10+ (Windows, WASAPI loopback via `PyAudioWPatch`)
- **Backend Server:** `FastAPI`, `uvicorn`, `websockets` (`src/backend/server/`) exposing REST (`/api/*`), live WebSocket (`/ws`), and static `src/frontend/dist/` serving
- **Desktop UI:** React 18 + TypeScript + Tailwind CSS + Vite + KaTeX (`src/frontend/`) hosted in a native `pywebview` window (`main.py`), with legacy `customtkinter` fallback (`--legacy-tk`)
- **Audio & Transcription:** `PyAudioWPatch`, `faster-whisper`, `google-genai` (Gemini), `openai`
- **Tests:** Python `unittest` (compatible with `pytest`) + TypeScript/Vite build check (`tsc -b && vite build`)

### Key Features

- **Unified Single-Window AI Chat (`ChatPane` & `ChatComposer`):** Voice-recognized speaker questions, live streaming AI hints, and typed multi-turn chat all render in one unified `ChatPane` feed with optional **Use transcript context** toggle, quick-action prompt chips, stop/regenerate/new-chat controls, a collapsible `TranscriptPane` toggle (`Сховати транскрипт` / `Показати транскрипт`), and Markdown/JSON session export.
- **Expanded Gemini Model Catalog & Quick Switcher:** Curated `AVAILABLE_GEMINI_MODELS` (e.g., `gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-4-hydrogen`) and `AVAILABLE_GEMINI_TRANSCRIBER_MODELS` with a quick model selector in the main window, dropdown + custom model entry in `SettingsModal`, and automatic fallback persisted via `active_responder_model`.
- **Per-Widget UI Scaling (`ScalePopover`):** Independent scaling (`0.75x`–`1.60x`) for `header`, `toolbar`, `transcript`, `chat`, `composer`, and `logs` via the `Aa Масштаб` popover, with one-click reset and automatic persistence in `config.json` (`widget_scales`).
- **LaTeX Formula & Code Rendering (`KaTeX` + `highlight.js`):** Inline (`$...$`) and block (`$$...$$`) LaTeX math expressions rendered natively in the React UI with KaTeX (`remark-math` + `rehype-katex`), alongside syntax-highlighted code blocks (`rehype-highlight`) with one-click copy.
- **Cursor-Based Pane Resizing (`layout_ratios`):** Draggable horizontal and vertical splitters between `TranscriptPane` and `ChatPane`, above `ChatComposer`, and above `LogDrawer`, with clamped pane sizes automatically persisted in `config.json` (`layout_ratios`).
- **Instrument Controls:**
  - `HeaderBar`: segmented status pills (`Audio`, `Whisper`, `Gemini`), live audio activity indicator, and Settings modal trigger.
  - `Toolbar`: pause/resume capture, manual response trigger, auto-respond toggle, response interval slider, microphone toggle, log drawer toggle (with error count badge), and session export.
  - `TranscriptPane`: collapsible live transcript feed with search/filter and one-click copy.
  - `LogDrawer`: structured real-time process logs hidden by default on startup to maximize workspace area and toggled on/off from the toolbar.

### Folder Structure

```text
prompter/
├── main.py                          # Application entrypoint (FastAPI + pywebview, or --legacy-tk)
├── src/
│   ├── backend/                     # Core audio, transcription, AI, session & server services
│   │   ├── core/
│   │   │   ├── config.py            # Dataclass settings, JSON persistence, key loading
│   │   │   ├── events.py            # Thread-safe EventBus & AppState / StatusStore
│   │   │   └── logging.py           # Structured logger emitting to EventBus
│   │   ├── audio/
│   │   │   ├── devices.py           # Loopback & microphone device discovery
│   │   │   ├── recorder.py          # PyAudioWPatch recorder
│   │   │   └── transcriber.py       # Phrase segmentation, energy gating, queue worker
│   │   ├── providers/
│   │   │   ├── base.py              # TranscriberProvider & ResponderProvider protocols
│   │   │   ├── whisper_local.py     # Local faster-whisper transcription provider
│   │   │   ├── gemini.py            # Gemini transcription, streaming responder & chat
│   │   │   └── openai_whisper.py    # OpenAI Whisper API transcription provider
│   │   ├── session/
│   │   │   ├── store.py             # Transcript, Q&A & AI chat history store
│   │   │   └── exporter.py          # Markdown / plain-text / JSON session export
│   │   └── server/
│   │       ├── app.py               # FastAPI REST endpoints & static src/frontend/dist serving
│   │       ├── schemas.py           # Pydantic request/response schemas
│   │       └── ws.py                # WebSocketHub broadcasting EventBus events
│   ├── frontend/                    # React + TypeScript + Tailwind + Vite + KaTeX UI
│   │   ├── package.json             # Frontend dependencies & build scripts
│   │   ├── vite.config.ts           # Vite config & dev proxy to FastAPI
│   │   ├── src/                     # React components, hooks, REST/WS client & types
│   │   └── dist/                    # Production static bundle served by FastAPI
│   ├── ui/                          # Legacy CustomTkinter desktop UI (--legacy-tk fallback)
│   └── custom_speech_recognition/   # Speech recognition audio helpers
├── scripts/
│   ├── build_exe.py                 # PyInstaller --onedir Windows Prompter.exe builder
│   ├── remote_whisper_server.py     # Standalone GPU STT server for remote RTX 3090 host
│   └── run_tests.py                 # Unified syntax check, frontend build & unittest runner
├── tests/
│   ├── backend/                     # Backend & FastAPI server unit tests
│   ├── frontend/                    # Main entrypoint, React scaffold & legacy UI tests
│   └── e2e/                         # End-to-end FastAPI, WebSocket, chat & launch smoke tests
└── requirements.txt
```

---

## 🚀 Getting Started

### 📋 Prerequisites

- **Python 3.10+**
- **Node.js 18+ & npm** (for building the React + TypeScript + Vite frontend bundle)
- **Windows OS** (required for WASAPI speaker loopback via `PyAudioWPatch`)
- **FFmpeg** (required for audio decoding/processing)
- *(Optional)* API keys for cloud providers:
  - **Google Gemini API key** (for Gemini transcription/responses)
  - **OpenAI API key** (for OpenAI Whisper API transcription)

If FFmpeg is not installed on Windows, you can install it via [Chocolatey](https://chocolatey.org/) in an Administrator PowerShell:

```powershell
choco install ffmpeg
```

### 🔧 Installation

1. Clone the repository and enter the directory:

   ```powershell
   git clone https://github.com/SevaSk/prompter
   cd prompter
   ```

2. Create and activate a virtual environment (recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install Python dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Install frontend dependencies and build the production React bundle (`src/frontend/dist/`):

   ```powershell
   Push-Location src/frontend
   npm ci
   npm run build
   Pop-Location
   ```

5. *(Optional)* Configure API keys in `keys.py` (git-ignored) or environment variables:

   ```python
   # keys.py
   OPENAI_API_KEY = "your-openai-api-key"
   GEMINI_API_KEY = "your-gemini-api-key"
   ```

### 🎬 Running Prompter

Start the desktop application (FastAPI + React UI inside a native `pywebview` window):

```powershell
python main.py
```

To enable cloud API mode (`--api` / `--gemini`):

```powershell
python main.py --api
```

Optional launch flags:

```powershell
# Bind the local FastAPI server to an explicit port
python main.py --port 8765

# Launch the legacy CustomTkinter desktop UI instead of pywebview
python main.py --legacy-tk
```

For frontend UI development with hot-module reload, run `npm run dev` inside `src/frontend/` alongside the FastAPI backend.

### 📦 Building Standalone Windows Executable (`Prompter.exe`)

Install PyInstaller in your active virtual environment (if not already installed):

```powershell
pip install pyinstaller
```

Build the standalone `--onedir` bundle (`dist/Prompter/Prompter.exe`) using `scripts/build_exe.py`:

```powershell
# Build src/frontend/dist and package dist/Prompter/Prompter.exe
python scripts/build_exe.py

# Also create a Windows Desktop shortcut (Prompter.lnk)
python scripts/build_exe.py --shortcut
```

Optional build flags:
- `--skip-frontend-build` — reuse an existing `src/frontend/dist` without running `npm run build`
- `--onefile` — package into a single `dist/Prompter.exe` instead of `--onedir`
- `--console` — keep a console window attached for debugging

> **Note:** When running `dist/Prompter/Prompter.exe`, place optional `keys.py` or `config.json` in the same folder as `Prompter.exe` (or configure API keys via environment variables). Temporary PyInstaller `build/` and `.spec` files are written to a system temp directory so the repository stays clean.

---

## 🖥️ Remote RTX 3090 STT Setup (SSH Tunnel)

Prompter can offload speech-to-text transcription to a remote GPU machine (such as an **RTX 3090** PC) over an encrypted SSH tunnel using `scripts/remote_whisper_server.py`.

### 1. Remote GPU Host Setup

Copy `scripts/remote_whisper_server.py` to your RTX 3090 machine and install the server dependencies in a Python 3.10+ environment with CUDA support:

```bash
pip install fastapi uvicorn python-multipart faster-whisper
```

Start the server bound to `127.0.0.1` (recommended when tunneling over SSH). Use `--project-dir` or `--model-dir` to store downloaded Whisper models and HuggingFace cache in a custom directory:

```bash
# Store models in /data/prompter/models and HF_HOME in /data/prompter/.cache/huggingface
python remote_whisper_server.py --project-dir /data/prompter --model large-v3-turbo

# Or specify an explicit model directory and optional Bearer token
python remote_whisper_server.py \
  --host 127.0.0.1 \
  --port 8766 \
  --model large-v3-turbo \
  --model-dir /data/whisper-models \
  --api-key "your-secret-token"
```

Supported environment variable fallbacks:
- `PROMPTER_REMOTE_DIR` (fallback for `--project-dir`)
- `PROMPTER_MODEL_DIR` (fallback for `--model-dir`)
- `PROMPTER_REMOTE_STT_TOKEN` (fallback for `--api-key`)

The server exposes `GET /health` (GPU/model diagnostics) and `POST /transcribe` (multipart audio upload).

### 2. Connecting from Windows (Manual SSH or Auto-SSH Tunnel)

**Option A — Manual SSH port forward:**

```powershell
ssh -N -L 8766:127.0.0.1:8766 user@your-3090-host
```

Then in Prompter **Settings → Режим STT**, select **Remote GPU (SSH / RTX 3090)**, set **Server URL** to `http://127.0.0.1:8766`, and click **Перевірити з'єднання**.

**Option B — Built-in Auto-SSH Tunnel:**

In Prompter **Settings → Режим STT → Remote GPU (SSH / RTX 3090)**:
1. Enable **Auto-SSH Tunnel** (`remote_ssh_enabled`).
2. Set **SSH Host** (e.g., `user@your-3090-host` or an `~/.ssh/config` host alias with key-based auth), **SSH Port** (`22`), **Local Port** (`8766`), and **Remote Port** (`8766`).
3. Set **Server URL** to `http://127.0.0.1:8766`, choose your **Remote Whisper Model** (e.g., `large-v3-turbo`), and optionally enter the **API Token** matching `--api-key`.
4. Click **Перевірити з'єднання** to verify GPU availability, model, and latency.

---

## 🧪 Running Tests

Use the unified test runner in `scripts/run_tests.py` to run Python syntax checks, the frontend TypeScript/Vite build check, and `unittest` suites:

```powershell
# Run syntax + backend + frontend-build + frontend + e2e
python scripts/run_tests.py

# Verbose output
python scripts/run_tests.py -v

# Run a specific suite: syntax | backend | frontend-build | frontend | e2e
python scripts/run_tests.py --suite frontend-build -v
python scripts/run_tests.py --suite backend -v
python scripts/run_tests.py --suite frontend -v
python scripts/run_tests.py --suite e2e -v

# Treat missing/empty test directories as failures (useful in CI)
python scripts/run_tests.py --fail-on-missing
```

---

## 🔒 Configuration & privacy

- `config.json` is created locally on first run, is git-ignored, and holds your API keys and remote SSH settings. Never commit it. Keep other secrets in `.env` (git-ignored; only `.env.example` is tracked).
- Check that the tree contains no secrets or personal data before publishing:

```bash
python scripts/check_secrets.py            # scan tracked files
python scripts/check_secrets.py --history  # scan every blob in all git history
```

  Add exact personal strings (hostnames, usernames) to a local, git-ignored `.secrets-denylist` (one per line, `#` comments); any hit fails the scan.
- The Google key in `src/custom_speech_recognition` is the upstream SpeechRecognition library's public default, not a private credential.

## ⚠️ Limitations

- **Default Mic and Speaker:** Unless configured otherwise, Prompter listens to the system default microphone and speaker output devices.
- **Local Whisper Model:** Local transcription prioritizes low latency/resource usage; cloud API mode (`--api`) provides higher accuracy and broader language support.

## 📖 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! Feel free to open issues or submit pull requests to improve Prompter.
