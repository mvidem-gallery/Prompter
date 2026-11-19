# 🎧 Ecoute

Ecoute is a live transcription and AI response assistant for Windows that captures both your microphone input (**You**) and system speaker output (**Speaker**) in real time.

## Sponsored By: Recall.ai - Meeting Transcription API

If you’re working with speech detection or transcription for meetings, consider checking out [Recall.ai](https://www.recall.ai/product/meeting-transcription-api/?utm_source=github&utm_medium=sponsorship&utm_campaign=sevask-ecoute), an API that works with Zoom, Google Meet, Microsoft Teams, and more. Recall.ai diarizes by pulling the speaker data and separate audio streams from the meeting platforms, which means 100% accurate speaker diarization with actual speaker names and speaker emails.

## 📖 Demo

https://github.com/user-attachments/assets/5616421f-838d-439f-8b15-0df7b8d33459

---

## 🏗️ Architecture

Ecoute is structured around a modular separation between audio/transcription/AI services (`backend/`), the desktop GUI (`ui/` + `main.py`), and developer tooling (`scripts/`):

- **Runtime:** Python 3.10+ (Windows, WASAPI loopback via `PyAudioWPatch`)
- **Desktop UI:** `customtkinter`
- **Audio & Transcription:** `PyAudioWPatch`, `faster-whisper`, `google-genai` (Gemini), `openai`
- **Tests:** Python `unittest` (compatible with `pytest`)

### Folder Structure

```text
ecoute/
├── main.py                      # Thin CLI / application entrypoint
├── backend/                     # Core audio, transcription, AI & session services
│   ├── core/
│   │   ├── config.py            # Dataclass settings, JSON persistence, key loading
│   │   ├── events.py            # Thread-safe EventBus & AppState / StatusStore
│   │   └── logging.py           # Structured logger emitting to EventBus
│   ├── audio/
│   │   ├── devices.py           # Loopback & microphone device discovery
│   │   ├── recorder.py          # PyAudioWPatch recorder
│   │   └── transcriber.py       # Phrase segmentation, energy gating, queue worker
│   ├── providers/
│   │   ├── base.py              # TranscriberProvider & ResponderProvider protocols
│   │   ├── whisper_local.py     # Local faster-whisper transcription provider
│   │   ├── gemini.py            # Gemini transcription & streaming responder
│   │   └── openai_whisper.py    # OpenAI Whisper API transcription provider
│   └── session/
│       ├── store.py             # Transcript & Q&A history store
│       └── exporter.py          # Markdown / JSON session export
├── ui/                          # Modular CustomTkinter desktop UI
│   ├── theme.py                 # Centralized colors, typography, spacing, status styles
│   ├── app.py                   # EcouteApp controller subscribing to backend events
│   └── components/
│       ├── header.py
│       ├── toolbar.py
│       ├── transcript_pane.py
│       ├── response_pane.py
│       ├── settings_modal.py
│       └── log_drawer.py
├── scripts/
│   └── run_tests.py             # Unified syntax check & unittest runner
├── tests/
│   ├── backend/                 # Backend unit tests (mocked audio/API clients)
│   ├── frontend/                # UI state & component unit tests
│   └── e2e/                     # End-to-end tests
└── requirements.txt
```

> **Migration note:** During the modular redesign rollout, legacy root modules (`AppLogger.py`, `AudioRecorder.py`, `AudioTranscriber.py`, `TranscriberModels.py`, `GeminiResponder.py`) remain in place so `main.py` stays functional until `ui/app.py` wiring is complete.

---

## 🚀 Getting Started

### 📋 Prerequisites

- **Python 3.10+**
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
   git clone https://github.com/SevaSk/ecoute
   cd ecoute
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

4. *(Optional)* Configure API keys in `keys.py` (git-ignored) or environment variables:

   ```python
   # keys.py
   OPENAI_API_KEY = "your-openai-api-key"
   GEMINI_API_KEY = "your-gemini-api-key"
   ```

### 🎬 Running Ecoute

Start the desktop application:

```powershell
python main.py
```

To enable cloud API mode (`--api` / `--gemini`):

```powershell
python main.py --api
```

---

## 🧪 Running Tests

Use the unified test runner in `scripts/run_tests.py` to run syntax checks and `unittest` suites:

```powershell
# Run syntax checks + tests/backend + tests/frontend (and tests/e2e if present)
python scripts/run_tests.py

# Verbose output
python scripts/run_tests.py -v

# Run a specific suite: syntax | backend | frontend | e2e
python scripts/run_tests.py --suite backend -v
python scripts/run_tests.py --suite frontend -v

# Treat missing/empty test directories as failures (useful in CI)
python scripts/run_tests.py --fail-on-missing
```

---

## ⚠️ Limitations

- **Default Mic and Speaker:** Unless configured otherwise, Ecoute listens to the system default microphone and speaker output devices.
- **Local Whisper Model:** Local transcription prioritizes low latency/resource usage; cloud API mode (`--api`) provides higher accuracy and broader language support.

## 📖 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! Feel free to open issues or submit pull requests to improve Ecoute.
