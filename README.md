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
- **Desktop UI:** `customtkinter`, `matplotlib` & `pillow` (for high-DPI dark-mode LaTeX formula rendering)
- **Audio & Transcription:** `PyAudioWPatch`, `faster-whisper`, `google-genai` (Gemini), `openai`
- **Tests:** Python `unittest` (compatible with `pytest`)

### Key Features

- **Unified Single-Window AI Chat (`ChatPane` & `ChatComposer`):** Voice-recognized speaker questions, live streaming AI hints, and typed multi-turn chat all render in one unified `ChatPane` feed with optional **Use transcript context** toggle, quick-action prompt chips, stop/regenerate/new-chat controls, a collapsible `TranscriptPane` toggle (`Сховати транскрипт` / `Показати транскрипт`), and Markdown/JSON session export.
- **Expanded Gemini Model Catalog & Quick Switcher:** Curated `AVAILABLE_GEMINI_MODELS` (e.g., `gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-4-hydrogen`) and `AVAILABLE_GEMINI_TRANSCRIBER_MODELS` with a quick model selector in the main window, dropdown + custom model entry in `SettingsModal`, and automatic fallback persisted via `active_responder_model`.
- **Per-Widget UI Scaling (`WidgetScalePopover`):** Independent scaling (`0.75x`–`1.60x`) for `header`, `toolbar`, `transcript`, `chat`, `composer`, and `logs` via the `Aa Масштаб` popover, with one-click reset and automatic persistence in `config.json` (`widget_scales`).
- **LaTeX Formula & Code Rendering (`FormulaRenderer`):** Inline (`$...$`) and block (`$$...$$`) LaTeX math expressions (including `\text{...}`, `\textrm{...}`, and `\operatorname{...}` normalization) rendered to cached high-DPI dark-mode images via `matplotlib` + `pillow`, with automatic human-readable Unicode fallback (`format_fallback`) when matplotlib is unavailable or an expression cannot be parsed, plus framed code blocks with one-click copy.
- **Cursor-Based Pane Resizing (`SplitterHandle` & `layout_ratios`):** Draggable horizontal and vertical splitters (`sb_h_double_arrow` / `sb_v_double_arrow` resize cursors) between `TranscriptPane` and `ChatPane`, above `ChatComposer`, and above `LogDrawer`, with clamped pane sizes automatically persisted in `config.json` (`layout_ratios`).
- **Instrument Controls:**
  - `HeaderBar`: segmented status pills (`Audio`, `Whisper`, `Gemini`), live audio activity indicator, and Settings modal trigger.
  - `Toolbar`: pause/resume capture, manual response trigger, auto-respond toggle, response interval slider, microphone toggle, log drawer toggle (with error count badge), and session export.
  - `TranscriptPane`: collapsible live transcript feed with search/filter and one-click copy.
  - `LogDrawer`: structured real-time process logs hidden by default on startup to maximize workspace area and toggled on/off from the toolbar.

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
│   │   ├── gemini.py            # Gemini transcription, streaming responder & chat
│   │   └── openai_whisper.py    # OpenAI Whisper API transcription provider
│   └── session/
│       ├── store.py             # Transcript, Q&A & AI chat history store
│       └── exporter.py          # Markdown / plain-text / JSON session export
├── ui/                          # Modular CustomTkinter desktop UI
│   ├── theme.py                 # Centralized colors, typography, spacing, status styles
│   ├── app.py                   # EcouteApp controller subscribing to backend events
│   ├── rendering/
│   │   └── formula_renderer.py  # LaTeX segmentation, matplotlib rendering & LRU cache
│   └── components/
│       ├── header.py            # Status pills, audio activity indicator, settings button
│       ├── toolbar.py           # Capture, auto-respond, interval, mic & export controls
│       ├── transcript_pane.py   # Collapsible live transcript view with search/filter
│       ├── chat_pane.py         # Unified voice + live AI + multi-turn chat feed
│       ├── chat_composer.py     # Prompt input, quick-action chips & context toggle
│       ├── scale_popover.py    # Per-widget UI scaling popover (0.75x - 1.60x)
│       ├── settings_modal.py    # Audio device, model catalog & prompt settings dialog
│       ├── splitter.py          # Draggable horizontal/vertical pane splitter handles
│       └── log_drawer.py        # Default-hidden collapsible structured log drawer
├── scripts/
│   └── run_tests.py             # Unified syntax check & unittest runner
├── tests/
│   ├── backend/                 # Backend unit tests (mocked audio/API clients)
│   ├── frontend/                # UI state, formula renderer & component unit tests
│   └── e2e/                     # End-to-end pipeline, chat & unified window smoke tests
└── requirements.txt
```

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
