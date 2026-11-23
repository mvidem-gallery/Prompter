import React from "react";
import {
  AudioLines,
  BookOpen,
  Download,
  FileJson,
  FileText,
  Mic,
  MicOff,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  Radio,
  Square,
  Trash2,
  Wifi,
} from "lucide-react";
import type { PromptProfile } from "../types/api";

interface ActionToolbarProps {
  scale: number;
  recording: boolean;
  micEnabled: boolean;
  liveMode: boolean;
  showTranscript: boolean;
  promptProfiles: PromptProfile[];
  activePromptProfileId: string;
  onSelectPromptProfile: (profileId: string) => void;
  onOpenPromptProfiles: () => void;
  transcriptionMode: string;
  sshEnabled: boolean;
  includeTranscriptContext: boolean;
  onToggleTranscriptContext: () => void;
  onOpenSshSettings: () => void;
  onOpenSttSettings: () => void;
  onToggleRecording: () => void;
  onToggleMic: () => void;
  onToggleLive: () => void;
  onToggleTranscript: () => void;
  onExportMd: () => void;
  onExportJson: () => void;
  onClearSession: () => void;
}

const STT_MODE_LABELS: Record<string, string> = {
  local: "Local",
  remote: "Remote",
  gemini: "Gemini",
  openai: "OpenAI",
};

export const ActionToolbar: React.FC<ActionToolbarProps> = ({
  scale,
  recording,
  micEnabled,
  liveMode,
  showTranscript,
  promptProfiles,
  activePromptProfileId,
  onSelectPromptProfile,
  onOpenPromptProfiles,
  transcriptionMode,
  sshEnabled,
  includeTranscriptContext,
  onToggleTranscriptContext,
  onOpenSshSettings,
  onOpenSttSettings,
  onToggleRecording,
  onToggleMic,
  onToggleLive,
  onToggleTranscript,
  onExportMd,
  onExportJson,
  onClearSession,
}) => {
  const isSshActive = transcriptionMode === "remote" && sshEnabled;
  const sttLabel = STT_MODE_LABELS[transcriptionMode] ?? (transcriptionMode || "Local");
  return (
    <div
      style={{ fontSize: `${13 * scale}px` }}
      className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-gemini-border/60 bg-gemini-bg px-4 py-2"
    >
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={onToggleRecording}
          className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-medium transition ${
            recording
              ? "bg-gemini-danger/20 text-gemini-danger ring-1 ring-gemini-danger/50 hover:bg-gemini-danger/30"
              : "bg-gemini-accent text-gemini-bg hover:bg-gemini-accentHover"
          }`}
        >
          {recording ? (
            <>
              <Square className="h-3.5 w-3.5 fill-current" />
              <span>Зупинити запис</span>
            </>
          ) : (
            <>
              <Play className="h-3.5 w-3.5 fill-current" />
              <span>Почати запис</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={onToggleMic}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 transition ${
            micEnabled
              ? "border-gemini-success/50 bg-gemini-success/15 text-gemini-success hover:bg-gemini-success/25"
              : "border-gemini-border bg-gemini-surface text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
          }`}
          title="Увімкнути/вимкнути мікрофон"
        >
          {micEnabled ? <Mic className="h-3.5 w-3.5" /> : <MicOff className="h-3.5 w-3.5" />}
          <span>Мікрофон: {micEnabled ? "Увімк." : "Вимк."}</span>
        </button>

        <button
          type="button"
          role="switch"
          aria-checked={liveMode}
          onClick={onToggleLive}
          className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 transition ${
            liveMode
              ? "border-gemini-success/50 bg-gemini-success/15 text-gemini-success hover:bg-gemini-success/25"
              : "border-gemini-border bg-gemini-surface text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
          }`}
          title="Увімкнути або вимкнути автоматичні Live-відповіді під час транскрипції"
        >
          <Radio className={`h-3.5 w-3.5 ${liveMode ? "animate-pulse" : ""}`} />
          <span>Live</span>
          <span
            className={`relative inline-flex h-4 w-7 shrink-0 items-center rounded-full transition-colors ${
              liveMode ? "bg-gemini-success" : "bg-gemini-border"
            }`}
          >
            <span
              className={`inline-block h-3 w-3 transform rounded-full bg-white transition-transform ${
                liveMode ? "translate-x-3.5" : "translate-x-0.5"
              }`}
            />
          </span>
        </button>

        <button
          type="button"
          onClick={onToggleTranscript}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 transition ${
            showTranscript
              ? "border-gemini-accent/50 bg-gemini-accent/10 text-gemini-accent"
              : "border-gemini-border bg-gemini-surface text-gemini-text hover:bg-gemini-hover"
          }`}
          title="Показати або згорнути панель транскрипту"
        >
          {showTranscript ? (
            <PanelLeftClose className="h-3.5 w-3.5" />
          ) : (
            <PanelLeftOpen className="h-3.5 w-3.5" />
          )}
          <span>Транскрипт</span>
        </button>

        <span className="hidden h-5 w-px bg-gemini-border/70 sm:inline-block" />

        {/* Quick Profile Switcher + Modal Trigger */}
        <div className="inline-flex items-center gap-1">
          {promptProfiles.length > 0 && (
            <select
              aria-label="Швидкий вибір профілю"
              value={activePromptProfileId}
              onChange={(e) => onSelectPromptProfile(e.target.value)}
              className="max-w-[160px] rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-text outline-none transition hover:border-gemini-accent/60 focus:border-gemini-accent"
              title="Швидке перемикання профілю промптів"
            >
              {promptProfiles.map((p) => (
                <option key={p.id} value={p.id} className="bg-gemini-surface text-gemini-text">
                  {p.name}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={onOpenPromptProfiles}
            className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-text transition hover:bg-gemini-hover"
            title="Налаштування профілів промптів"
            aria-label="Відкрити профілі промптів"
          >
            <BookOpen className="h-3.5 w-3.5 text-gemini-accent" />
            <span className="hidden md:inline">Профілі</span>
          </button>
        </div>

        {/* Quick STT Mode Indicator */}
        <button
          type="button"
          onClick={onOpenSttSettings}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-text transition hover:border-gemini-accent/60 hover:bg-gemini-hover"
          title="Відкрити налаштування режиму STT"
        >
          <AudioLines className="h-3.5 w-3.5 text-gemini-accent" />
          <span>STT: {sttLabel}</span>
        </button>

        {/* Quick SSH Connection Status */}
        <button
          type="button"
          onClick={onOpenSshSettings}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 transition ${
            isSshActive
              ? "border-gemini-success/50 bg-gemini-success/15 text-gemini-success hover:bg-gemini-success/25"
              : "border-gemini-border bg-gemini-surface text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
          }`}
          title="Відкрити налаштування SSH / Remote GPU"
        >
          <Wifi className="h-3.5 w-3.5" />
          <span>{isSshActive ? "SSH: Увімк." : "SSH: Вимк."}</span>
        </button>

        {/* Quick Transcript Context Toggle */}
        <button
          type="button"
          role="switch"
          aria-checked={includeTranscriptContext}
          onClick={onToggleTranscriptContext}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 transition ${
            includeTranscriptContext
              ? "border-gemini-accent/50 bg-gemini-accent/15 text-gemini-accent hover:bg-gemini-accent/25"
              : "border-gemini-border bg-gemini-surface text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
          }`}
          title="Передавати транскрипт як контекст у чат"
        >
          <FileText className="h-3.5 w-3.5" />
          <span>{includeTranscriptContext ? "Контекст: Увімк." : "Контекст: Вимк."}</span>
        </button>
      </div>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onExportMd}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-text transition hover:bg-gemini-hover"
          title="Експортувати сесію у Markdown"
        >
          <Download className="h-3.5 w-3.5 text-gemini-accent" />
          <span>MD</span>
        </button>

        <button
          type="button"
          onClick={onExportJson}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-text transition hover:bg-gemini-hover"
          title="Експортувати сесію у JSON"
        >
          <FileJson className="h-3.5 w-3.5 text-gemini-purple" />
          <span>JSON</span>
        </button>

        <button
          type="button"
          onClick={onClearSession}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-surface px-2.5 py-1.5 text-gemini-muted transition hover:border-gemini-danger/50 hover:bg-gemini-danger/10 hover:text-gemini-danger"
          title="Очистити сесію"
        >
          <Trash2 className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Очистити</span>
        </button>
      </div>
    </div>
  );
};
