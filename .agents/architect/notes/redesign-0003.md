# Redesign decisions for queued Prompt 0003 (human, 2026-12-01)

- Scope: the React UI **and** the legacy Tk UI (`--legacy-tk`), the Tk UI following the same layout.
- Layout: **command bar.** One top bar with chips/popovers:
  `● REC mm:ss` | `Live ◉` | `Mic ◉` || `Profile ▾` | `STT: <machine> · <model> ▾` | `AI: <model> ▾` | `⚙`.
  The STT popover chooses the machine (local / remote / gemini / openai) plus that machine's model (whisper size
  locally, remote whisper model, gemini transcriber model). The AI popover chooses the provider and the model.
  The workspace below: transcript | chat + composer. A slim status footer (Audio · Whisper · AI statuses from the
  per-component status map), a logs toggle and the Aa scale.
- Style: refresh the current dark theme **and add a light theme** with a toggle (persisted in config).
- Settings modal stays for rarely-used settings; everything in the command bar is removed from the modal's "must
  visit" path.
