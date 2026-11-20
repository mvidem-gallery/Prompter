import React from "react";
import {
  Download,
  FileJson,
  Mic,
  MicOff,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  Square,
  Trash2,
} from "lucide-react";

interface ActionToolbarProps {
  scale: number;
  recording: boolean;
  micEnabled: boolean;
  showTranscript: boolean;
  onToggleRecording: () => void;
  onToggleMic: () => void;
  onToggleTranscript: () => void;
  onExportMd: () => void;
  onExportJson: () => void;
  onClearSession: () => void;
}

export const ActionToolbar: React.FC<ActionToolbarProps> = ({
  scale,
  recording,
  micEnabled,
  showTranscript,
  onToggleRecording,
  onToggleMic,
  onToggleTranscript,
  onExportMd,
  onExportJson,
  onClearSession,
}) => {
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
