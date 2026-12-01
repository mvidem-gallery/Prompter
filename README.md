# 🎧 Prompter

Prompter is a live transcription and AI assistant for Windows. It listens to your microphone (**You**) and to the sound playing on your computer (**Speaker**), turns both into a running transcript, and uses an AI model (Gemini or Claude) to suggest answers in real time. You can also chat with the model, attach files as context, and export the whole session.

## 📖 Demo

https://github.com/user-attachments/assets/5616421f-838d-439f-8b15-0df7b8d33459

---

## 📋 Requirements

- **Windows** (speaker capture uses WASAPI loopback)
- **Python 3.10+**
- **Node.js 18+ and npm** (to build the web UI once)
- **FFmpeg** for audio decoding. If it is missing, install it from an Administrator PowerShell with [Chocolatey](https://chocolatey.org/):

  ```powershell
  choco install ffmpeg
  ```

- *(Optional)* API keys for cloud providers: **Google Gemini**, **OpenAI** (Whisper API transcription) and **Anthropic Claude**. Local Whisper transcription works without any key, but AI answers need a Gemini or Claude key.

## 🚀 Install and first run

```powershell
git clone <repository-url>
cd prompter

# Create and activate a virtual environment (recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Python dependencies
pip install -r requirements.txt

# Build the web UI (creates src/frontend/dist/)
Push-Location src/frontend
npm ci
npm run build
Pop-Location

# Start the app
python main.py
```

Prompter opens in its own desktop window. Enter your API keys in **Налаштування** (see below), or put them in a git-ignored `keys.py` or in environment variables:

```python
# keys.py
OPENAI_API_KEY = "your-openai-api-key"
GEMINI_API_KEY = "your-gemini-api-key"
```

### Launch flags

| Flag | Effect |
| :-- | :-- |
| `--api` (or `--gemini`) | Start with Gemini cloud transcription |
| `--openai` | Start with OpenAI Whisper transcription |
| `--local` | Start with local Whisper transcription (the default) |
| `--mic` | Start with the microphone enabled |
| `--port <N>` | Bind the local server to an explicit port |
| `--config <path>` | Use a different `config.json` |
| `--legacy-tk` | Use the older CustomTkinter window instead of the web UI |

```powershell
python main.py --api
python main.py --port 8765
python main.py --legacy-tk
```

## 🖥️ Using the app

The interface labels are in Ukrainian; they are quoted below exactly as they appear.

### Top bar (`Командна панель`)

- **REC** starts and stops recording. While recording it shows a timer; the shortcut is `Ctrl+Shift+R`.
- **Live** switches automatic AI answers on and off while transcription is running. With Live on, the transcript is listed per speaker with timestamps; with it off, it is shown as continuous text.
- **Mic** switches your microphone on and off (the Speaker side is captured via system loopback).
- **Profile chip** (profile name with ▾, tooltip `Профіль промптів`) picks the active prompt profile. `Керувати…` opens the profile manager and `Новий профіль` creates a profile.
- **STT chip** (`STT: <mode> · <model>`) picks the speech-to-text engine: `Local`, `Remote`, `Gemini` or `OpenAI`, the model and the language (for example `uk`, `en`, `auto`). For `Remote` it also shows the connection status and a `Тест з'єднання` button. If you change engine or model while recording, a notice appears with `Застосувати й перезапустити запис`. `Детальні налаштування…` opens the matching part of Settings.
- **AI chip** (`AI: <model>`) picks the answer provider (`Gemini` or `Claude`), the model, or a custom model name.
- The sun/moon button switches between dark and light theme, and the gear button (`Налаштування`) opens Settings.

### Transcript (`Транскрипт розмови`)

- Shows what was heard, with an entry counter. Use `Пошук у транскрипті...` to filter by text or speaker.
- Copy the transcript with the copy button, empty it with `Очистити`, and collapse or expand the pane with the panel button (`Згорнути транскрипт` / `Показати транскрипт`).
- The `Нове повідомлення` box at the bottom collects new lines automatically. `Надіслати` sends them to the chat; `Очистити` discards them.
- Select any text in the transcript and a small menu appears: **Select** puts the text into the chat input, **Send selected** sends it to the AI right away.

### Chat (`Чат та AI-підказки`)

- Questions heard in the conversation, live AI hints, and the questions you type all appear in one feed. Answers support Markdown, code blocks and LaTeX formulas, and show the model name and response time.
- Type in the input box: `Enter` sends, `Shift+Enter` adds a new line, `Ctrl+K` focuses the input.
- Quick chips `Поясни`, `Формула`, `Код` and `Підсумуй` prefill a ready-made prompt.
- The checkbox `Контекст транскрипту` includes the transcript in what the AI sees.
- The paperclip attaches context files (text, code, PDF, images); you can also drag files onto the input. Click a file chip to switch it on or off for the context, or remove it with ×.
- While an answer is being generated, the send button becomes a stop button (`Зупинити генерацію`; `Esc` also stops). Under the last answer, `Копіювати` copies it and `Повторити` generates it again.
- `Очистити чат` empties the chat history.

### Prompt profiles

A profile is a pair of system prompts: instructions for live hints and instructions for the chat. The window `Профілі промптів AI` lists built-in templates (`Технічна співбесіда`, `Студент / Навчання`) and your own profiles. You can create (`+ Новий профіль`), clone, edit, delete or reset a profile, and activate it with `Активувати` (or `Зберегти та активувати`). The prompts can also be edited directly in Settings, and `Зберегти як профіль` saves them as a new profile.

### Settings (`Налаштування Prompter`)

- **Режим STT** — `Local Whisper`, `Remote GPU (SSH)`, `Gemini Audio` or `OpenAI Whisper`, plus the transcription language and the model for each mode.
- **Провайдер AI-відповідей** and the active model, with the option to add your own model name.
- **API-ключі (AI моделі)** — `Gemini API Key`, `Anthropic / Claude API Key`, `OpenAI API Key`. An empty field falls back to `keys.py` or environment variables.
- **Системний звук (Loopback)** and **Мікрофон** — pick audio devices, or keep `За замовчуванням`.
- **Чутливість аудіо (Energy Threshold)** — 100 to 4000; lower is more sensitive.
- **Авто-підказки під час інтерв'ю** and **Макс. повідомлень у контексті чату**.
- **Системний промпт інтерв'ю** and **Системний промпт чату**.

Press `Зберегти` to apply changes, or `Скасувати` to discard them.

### Bottom bar, scaling, logs and export

- The status bar shows `Audio`, `Whisper` and `AI` status with colored dots, and the WebSocket connection state.
- `export ▾` saves the session as `Markdown (.md)` or `JSON (.json)`. `Очистити сесію` deletes the transcript, chat and context files after confirmation.
- `logs` shows or hides the event log (`Журнал подій`), which can be filtered by `ALL`, `INFO`, `WARNING` and `ERROR`; a red badge counts errors.
- `Aa` opens `Масштаб віджетів`: separate sliders (75%–160%) for the top bar, transcript, chat, input and logs, and `100%` resets them.
- Drag the splitters between panes to resize them. Scales and pane sizes are remembered between runs.

## 🖥️ Optional: remote GPU speech-to-text

Prompter can send audio to a remote machine with an NVIDIA GPU for faster, more accurate Whisper transcription. The connection goes through an SSH tunnel.

### 1. Set up the remote machine

Copy `scripts/remote_whisper_server.py` to the remote machine and install its dependencies in a Python 3.10+ environment with CUDA support:

```bash
pip install fastapi uvicorn python-multipart faster-whisper
```

Start the server bound to `127.0.0.1` (recommended when tunneling over SSH). `--project-dir` or `--model-dir` choose where models and the HuggingFace cache are stored:

```bash
# Store models in /data/prompter/models and HF_HOME in /data/prompter/.cache/huggingface
python remote_whisper_server.py --project-dir /data/prompter --model large-v3-turbo

# Or give an explicit model directory and an optional Bearer token
python remote_whisper_server.py \
  --host 127.0.0.1 \
  --port 8766 \
  --model large-v3-turbo \
  --model-dir /data/whisper-models \
  --api-key "your-secret-token"
```

Environment variable fallbacks: `PROMPTER_REMOTE_DIR` (for `--project-dir`), `PROMPTER_MODEL_DIR` (for `--model-dir`) and `PROMPTER_REMOTE_STT_TOKEN` (for `--api-key`).

The server exposes `GET /health` (GPU and model diagnostics) and `POST /transcribe` (multipart audio upload).

### 2. Connect from Windows

**Option A: manual SSH port forward**

```powershell
ssh -N -L 8766:127.0.0.1:8766 user@gpu-host
```

In **Налаштування → Режим STT** choose `Remote GPU (SSH)`, set **Server URL** to `http://127.0.0.1:8766`, and press `Перевірити з'єднання`.

**Option B: built-in Auto-SSH tunnel**

In **Налаштування → Режим STT → Remote GPU (SSH)**:

1. Tick `Auto-SSH Tunnel (автоматичний ssh -N -L тунель)`.
2. Fill in **SSH Host** (for example `user@gpu-host`, or a host alias from your SSH config; key-based login is needed), **SSH Port** (`22`), **Local Port** (`8766`) and **Remote Port** (`8766`). **Remote Working Dir** and **Remote Start Command** are optional.
3. Set **Server URL** to `http://127.0.0.1:8766`, choose the remote Whisper model, and enter the **API Token** if you started the server with `--api-key`.
4. Press `Перевірити з'єднання`. A successful test shows `З'єднано` with the GPU name, model and latency; a failure shows the error.

You can also run the test from the STT chip in the top bar (`Тест з'єднання`).

## 📦 Building `Prompter.exe`

Install PyInstaller in your virtual environment, then build the `--onedir` bundle (`dist/Prompter/Prompter.exe`):

```powershell
pip install pyinstaller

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

## 🔒 Configuration & privacy

- `config.json` is created locally on first run, is git-ignored, and holds your API keys and remote SSH settings. Never commit it. Keep other secrets in `.env` (git-ignored; only `.env.example` is tracked).
- Check that the tree contains no secrets or personal data before publishing:

```bash
python scripts/check_secrets.py            # scan tracked files
python scripts/check_secrets.py --history  # scan every blob in all git history
```

  Add exact personal strings (hostnames, usernames) to a local, git-ignored `.secrets-denylist` (one per line, `#` comments); any hit fails the scan.
- The Google key in `src/custom_speech_recognition` is the upstream SpeechRecognition library's public default, not a private credential.

## 🛠️ Troubleshooting & limitations

- **Nothing is transcribed:** unless configured otherwise, Prompter uses the system default microphone and speaker output. Pick specific devices in Settings (`Системний звук (Loopback)`, `Мікрофон`).
- **Too much or too little speech detected:** adjust `Чутливість аудіо (Energy Threshold)` in Settings.
- **An STT change has no effect:** engine and model changes apply after the recording restarts (`Застосувати й перезапустити запис`).
- **No AI answers:** check that the key for the selected provider is set under `API-ключі (AI моделі)`, and open `logs` to look for errors.
- **Remote GPU does not connect:** run `Перевірити з'єднання`, and make sure the tunnel is up, the server is running (`GET /health`), and the port and token match.
- **Blank window or missing UI:** rebuild the frontend (`npm ci` and `npm run build` in `src/frontend`).
- **Accuracy:** local Whisper favors low latency and low resource use; cloud (`--api`) or remote GPU transcription gives higher accuracy and broader language support.
- Prompter supports Windows only.

## 👩‍💻 For developers

```powershell
# Syntax checks, frontend build check, and unit/e2e tests
python scripts/run_tests.py
python scripts/run_tests.py --suite backend -v   # syntax | backend | frontend-build | frontend | e2e

# Frontend dev server with hot reload (run alongside python main.py)
Push-Location src/frontend
npm run dev
Pop-Location
```

## 📖 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! Feel free to open issues or submit pull requests to improve Prompter.
