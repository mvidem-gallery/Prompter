# Prompt 0003: UI redesign (command bar, light/dark themes, React + legacy Tk)
Status: done
Branch: prompt/0003-ui-redesign
Opened: 2026-12-01

## Original prompt
"redesign the app for better UI, and easier access to important tools and settings". One click away: stream controls
(record / live / mic), profiles, the transcription machine (local/remote/...) with its model type, and the AI model.
Redesign the legacy Tk UI too. Decisions are in notes/redesign-0003.md (command bar layout; refreshed dark theme plus a
light theme with a toggle).

## Plan
1. backend (big, contract): `ui_theme: "dark" | "light"` in AppConfig (default "dark"; normalized; accepted by
   PUT /api/config; returned in the config) plus the contract update. WS: accept, then close(4401) on a bad
   token/origin (the 0002 follow-up).
2. frontend (big): React command bar replacing HeaderBar + ActionToolbar; Profile / STT / AI popovers; status
   footer; theme tokens (CSS variables) with dark + light and a toggle persisted in `ui_theme`; a slimmer
   SettingsModal.
3. frontend (big): legacy Tk UI (`src/ui/**`) with the same command-bar layout and both themes.
4. architect-ops: update e2e/UI tests as needed; full-suite verification.

## Summary
React: a CommandBar replaces HeaderBar+ActionToolbar (REC with a timer, Live/Mic, Profile, STT machine+model+language
with a remote test and apply-and-restart, AI provider+model, theme toggle, settings); a StatusFooter (status dots,
WS, export, clear with a confirm, logs, Aa); gemini-* colors as CSS variables with dark + light (AA) themes (fe-0004).
Tk: the same command bar/footer and identical palettes, live theme switching (fe-0005). Backend: ui_theme config
field, WS accept-then-close 4401 (be-0003, contract dcb3a7a). E2E repointed to the CommandBar (ops-0003). The full
suite passes.
