import React from "react";
import {
  Activity,
  AudioLines,
  BookOpen,
  ScrollText,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { WsStatus } from "../hooks/useWebSocket";
import type { PromptProfile, StatusInfo } from "../types/api";

interface HeaderBarProps {
  scale: number;
  wsStatus: WsStatus;
  recording: boolean;
  generating: boolean;
  models: string[];
  activeModel: string;
  onSelectModel: (model: string) => void;
  promptProfiles: PromptProfile[];
  activePromptProfileId: string;
  onSelectPromptProfile: (profileId: string) => void;
  onOpenPromptProfiles: () => void;
  onCreatePromptProfile?: () => void;
  transcriptionMode: string;
  onOpenSttSettings: () => void;
  showLogs: boolean;
  onToggleLogs: () => void;
  showScalePopover: boolean;
  onToggleScalePopover: () => void;
  onOpenSettings: () => void;
  statusBadge?: StatusInfo;
}

const STT_MODE_LABELS: Record<string, string> = {
  local: "Local",
  remote: "Remote",
  gemini: "Gemini",
  openai: "OpenAI",
};

export const HeaderBar: React.FC<HeaderBarProps> = ({
  scale,
  wsStatus,
  recording,
  generating,
  models,
  activeModel,
  onSelectModel,
  promptProfiles,
  activePromptProfileId,
  onSelectPromptProfile,
  onOpenPromptProfiles,
  onCreatePromptProfile,
  transcriptionMode,
  onOpenSttSettings,
  showLogs,
  onToggleLogs,
  showScalePopover,
  onToggleScalePopover,
  onOpenSettings,
  statusBadge,
}) => {
  const sttLabel = STT_MODE_LABELS[transcriptionMode] ?? (transcriptionMode || "Local");
  return (
    <header
      style={{ fontSize: `${14 * scale}px` }}
      className="flex shrink-0 items-center justify-between border-b border-gemini-border/70 bg-gemini-surface px-4 py-2.5"
    >
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-gemini-accent/25 to-gemini-purple/25 text-gemini-accent">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-[1.05em] font-semibold leading-tight text-gemini-text">
              Prompter
            </h1>
            <p className="text-[0.72em] text-gemini-muted">
              AI Interview &amp; Chat Assistant
            </p>
          </div>
        </div>

        {/* Live status pill */}
        <div className="hidden items-center gap-2 rounded-full border border-gemini-border/70 bg-gemini-bg/70 px-3 py-1 text-[0.78em] sm:flex">
          <span
            className={`h-2 w-2 rounded-full ${
              recording
                ? "animate-pulse bg-gemini-danger"
                : generating
                ? "animate-pulse bg-gemini-accent"
                : "bg-gemini-success"
            }`}
          />
          <span className="text-gemini-text">
            {recording
              ? "Запис аудіо"
              : generating
              ? "Генерація..."
              : statusBadge?.text || "Готовий"}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {/* Quick Prompt Profile switcher + modal trigger */}
        {promptProfiles.length > 0 && (
          <select
            aria-label="Активний профіль промптів"
            value={activePromptProfileId}
            onChange={(e) => {
              if (e.target.value === "__create_new__") {
                onCreatePromptProfile?.();
                return;
              }
              onSelectPromptProfile(e.target.value);
            }}
            className="max-w-[180px] rounded-xl border border-gemini-border bg-gemini-elevated px-2.5 py-1.5 text-[0.82em] text-gemini-text outline-none transition hover:border-gemini-accent/60 focus:border-gemini-accent"
            title="Швидке перемикання профілю промптів"
          >
            {promptProfiles.map((p) => (
              <option key={p.id} value={p.id} className="bg-gemini-surface text-gemini-text">
                {p.name}
              </option>
            ))}
            <option value="__create_new__" className="bg-gemini-surface text-gemini-accent">
              + Створити профіль...
            </option>
          </select>
        )}

        <button
          type="button"
          onClick={onOpenPromptProfiles}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-2.5 py-1.5 text-[0.82em] text-gemini-text transition hover:bg-gemini-hover"
          title="Профілі промптів"
          aria-label="Профілі промптів"
        >
          <BookOpen className="h-3.5 w-3.5 text-gemini-accent" />
          <span className="hidden lg:inline">Профілі</span>
        </button>

        {/* Quick Gemini model switcher */}
        <select
          aria-label="Активна модель Gemini"
          value={activeModel}
          onChange={(e) => onSelectModel(e.target.value)}
          className="max-w-[190px] rounded-xl border border-gemini-border bg-gemini-elevated px-2.5 py-1.5 text-[0.82em] text-gemini-text outline-none transition hover:border-gemini-accent/60 focus:border-gemini-accent"
        >
          {models.map((m) => (
            <option key={m} value={m} className="bg-gemini-surface text-gemini-text">
              {m}
            </option>
          ))}
        </select>

        {/* Quick STT Mode Indicator */}
        <button
          type="button"
          onClick={onOpenSttSettings}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-2.5 py-1.5 text-[0.82em] text-gemini-text transition hover:border-gemini-accent/60 hover:bg-gemini-hover"
          title="Відкрити налаштування режиму STT"
        >
          <AudioLines className="h-3.5 w-3.5 text-gemini-accent" />
          <span>STT: {sttLabel}</span>
        </button>

        {/* WS status icon */}
        <div
          className="flex items-center gap-1 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 px-2 py-1.5 text-[0.75em]"
          title={`WebSocket: ${wsStatus}`}
        >
          {wsStatus === "open" ? (
            <Wifi className="h-3.5 w-3.5 text-gemini-success" />
          ) : wsStatus === "connecting" ? (
            <Activity className="h-3.5 w-3.5 animate-pulse text-gemini-warn" />
          ) : (
            <WifiOff className="h-3.5 w-3.5 text-gemini-danger" />
          )}
        </div>

        {/* Scale popover toggle */}
        <button
          type="button"
          onClick={onToggleScalePopover}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[0.82em] transition ${
            showScalePopover
              ? "border-gemini-accent bg-gemini-accent/15 text-gemini-accent"
              : "border-gemini-border bg-gemini-elevated text-gemini-text hover:bg-gemini-hover"
          }`}
          title="Масштаб віджетів"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" />
          <span className="hidden md:inline">Масштаб</span>
        </button>

        {/* LogDrawer toggle (hidden by default) */}
        <button
          type="button"
          onClick={onToggleLogs}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[0.82em] transition ${
            showLogs
              ? "border-gemini-accent bg-gemini-accent/15 text-gemini-accent"
              : "border-gemini-border bg-gemini-elevated text-gemini-text hover:bg-gemini-hover"
          }`}
          title="Показати або сховати журнал логів"
        >
          <ScrollText className="h-3.5 w-3.5" />
          <span className="hidden md:inline">Логи</span>
        </button>

        {/* Settings modal button */}
        <button
          type="button"
          onClick={onOpenSettings}
          className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-2.5 py-1.5 text-[0.82em] text-gemini-text transition hover:bg-gemini-hover"
          title="Налаштування"
        >
          <Settings className="h-3.5 w-3.5" />
          <span className="hidden md:inline">Налаштування</span>
        </button>
      </div>
    </header>
  );
};
