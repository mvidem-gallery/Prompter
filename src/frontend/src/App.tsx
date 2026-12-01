import React, { useCallback, useEffect, useRef, useState } from "react";
import { apiClient } from "./api/client";
import { AUTH_ERROR_MESSAGE, onAuthError } from "./api/auth";
import { ChatComposer } from "./components/ChatComposer";
import { ChatPane } from "./components/ChatPane";
import { CommandBar, type Theme } from "./components/CommandBar";
import { StatusFooter } from "./components/StatusFooter";
import { LogDrawer } from "./components/LogDrawer";
import { PromptProfilesModal } from "./components/PromptProfilesModal";
import { ScalePopover } from "./components/ScalePopover";
import { SettingsModal, type SettingsSection } from "./components/SettingsModal";
import { SplitHandle } from "./components/SplitPane";
import { TranscriptPane } from "./components/TranscriptPane";
import { useWebSocket } from "./hooks/useWebSocket";
import {
  AVAILABLE_CLAUDE_MODELS,
  AVAILABLE_GEMINI_MODELS,
  DEFAULT_LAYOUT_RATIOS,
  DEFAULT_WIDGET_SCALES,
  type AppConfig,
  type AudioDeviceInfo,
  type ChatMessage,
  type ContextFileMeta,
  type LayoutRatios,
  type LogEntry,
  type ResponseEntry,
  type StatusInfo,
  type TranscriptEntry,
  type WidgetKey,
  type WidgetScales,
  type WsEventFrame,
} from "./types/api";

function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

function tsMillis(ts: string): number {
  const t = Date.parse(ts);
  return Number.isNaN(t) ? 0 : t;
}

/** Merge persisted live hints (state.responses) with chat messages, ordered by timestamp. */
function mergeFeed(messages: ChatMessage[], responses: ResponseEntry[]): ChatMessage[] {
  const hints: ChatMessage[] = responses.map((r) => ({
    role: "assistant",
    text: r.text,
    model_name: r.model_name,
    timestamp: r.timestamp,
    ttft_seconds: r.ttft_seconds ?? 0,
    elapsed_seconds: r.elapsed_seconds ?? 0,
    cancelled: false,
    message_id: `resp-${r.timestamp}`,
  }));
  const all = [...messages, ...hints].map((m, i) => ({ m, i }));
  all.sort((a, b) => tsMillis(a.m.timestamp) - tsMillis(b.m.timestamp) || a.i - b.i);
  return all.map((x) => x.m);
}

const THEME_STORAGE_KEY = "prompter.ui_theme";

function normalizeTheme(value: unknown): Theme {
  return value === "light" ? "light" : "dark";
}

function readStoredTheme(): Theme {
  try {
    return normalizeTheme(window.localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return "dark";
  }
}

function downloadTextFile(filename: string, content: string, mime = "text/plain;charset=utf-8") {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export const App: React.FC = () => {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [recording, setRecording] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [contextFiles, setContextFiles] = useState<ContextFileMeta[]>([]);
  const [uploadingFiles, setUploadingFiles] = useState(false);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  // Per-component statuses (audio, whisper, gemini, ...) shown in the footer; `gemini` is the AI badge.
  const [statuses, setStatuses] = useState<Record<string, StatusInfo>>({});
  const [inputDevices, setInputDevices] = useState<AudioDeviceInfo[]>([]);
  const [loopbackDevices, setLoopbackDevices] = useState<AudioDeviceInfo[]>([]);
  const [availableResponderModels, setAvailableResponderModels] = useState<string[]>(
    AVAILABLE_GEMINI_MODELS
  );
  const [availableClaudeModels, setAvailableClaudeModels] = useState<string[]>(
    AVAILABLE_CLAUDE_MODELS
  );
  const [availableTranscriberModels, setAvailableTranscriberModels] = useState<string[]>(
    AVAILABLE_GEMINI_MODELS
  );

  // UI toggles: LogDrawer is hidden by default
  const [showTranscript, setShowTranscript] = useState(true);
  const [showLogs, setShowLogs] = useState(false);
  const [showScalePopover, setShowScalePopover] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [settingsSection, setSettingsSection] = useState<SettingsSection | undefined>(undefined);
  const [showPromptProfiles, setShowPromptProfiles] = useState(false);
  const [promptProfilesInitialMode, setPromptProfilesInitialMode] = useState<"manage" | "create">("manage");
  const [promptProfilesDraftPrompts, setPromptProfilesDraftPrompts] = useState<
    { interview_system_prompt?: string; chat_system_prompt?: string } | undefined
  >(undefined);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const [scales, setScales] = useState<WidgetScales>(DEFAULT_WIDGET_SCALES);
  const [layoutRatios, setLayoutRatios] = useState<LayoutRatios>(DEFAULT_LAYOUT_RATIOS);
  const [composerInsert, setComposerInsert] = useState<{ id: number; text: string } | null>(null);

  // Theme: config.ui_theme wins; localStorage mirrors it so the first paint is right.
  const [localTheme, setLocalTheme] = useState<Theme>(readStoredTheme);
  const theme: Theme = config?.ui_theme ? normalizeTheme(config.ui_theme) : localTheme;
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      /* storage unavailable */
    }
  }, [theme]);

  const workspaceRef = useRef<HTMLDivElement | null>(null);
  const composerInputRef = useRef<HTMLTextAreaElement>(null);
  const layoutRatiosRef = useRef<LayoutRatios>(layoutRatios);
  layoutRatiosRef.current = layoutRatios;

  const loadState = useCallback(async () => {
    try {
      const state = await apiClient.getState();
      setConfig(state.config);
      setRecording(Boolean(state.recording));
      setGenerating(Boolean(state.chat_streaming));
      setTranscript(state.transcripts ?? []);
      setChat(mergeFeed(state.chat_messages ?? [], state.responses ?? []));
      setContextFiles(state.context_files ?? []);
      setLogs(state.logs ?? []);
      setScales({ ...DEFAULT_WIDGET_SCALES, ...(state.config.widget_scales ?? {}) });
      setLayoutRatios({ ...DEFAULT_LAYOUT_RATIOS, ...(state.config.layout_ratios ?? {}) });
      if (state.audio_devices) {
        setInputDevices(state.audio_devices.inputs ?? []);
        setLoopbackDevices(state.audio_devices.loopbacks ?? []);
      }
      if (state.available_gemini_models?.length) {
        setAvailableResponderModels(state.available_gemini_models);
      }
      if (state.available_claude_models?.length) {
        setAvailableClaudeModels(state.available_claude_models);
      }
      if (state.available_gemini_transcriber_models?.length) {
        setAvailableTranscriberModels(state.available_gemini_transcriber_models);
      }
      if (state.statuses) {
        setStatuses((prev) => ({ ...prev, ...state.statuses }));
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(
        err instanceof Error ? err.message : "Не вдалося підключитися до сервера Prompter"
      );
    }
  }, []);

  useEffect(() => {
    void loadState();
  }, [loadState]);

  const handleWsEvent = useCallback((frame: WsEventFrame) => {
    const p = frame.payload ?? {};

    if (frame.topic === "log") {
      const entry: LogEntry = {
        seq: Number(p.seq ?? frame.seq ?? Date.now()),
        level: String(p.level ?? "INFO"),
        source: String(p.source ?? "App"),
        message: String(p.message ?? ""),
        timestamp: String(p.timestamp ?? frame.timestamp ?? ""),
        formatted: String(p.formatted ?? ""),
      };
      setLogs((prev) => [...prev.slice(-499), entry]);
      return;
    }

    if (frame.topic === "status") {
      const component = String(p.component ?? "");
      if (component === "recording" || component === "audio") {
        if (typeof p.recording === "boolean") setRecording(p.recording);
      }
      if (component) {
        setStatuses((prev) => ({
          ...prev,
          [component]: {
            component,
            text: String(p.text ?? ""),
            kind: String(p.kind ?? "info"),
          },
        }));
      }
      return;
    }

    if (frame.topic === "transcript") {
      const entries = p.entries as TranscriptEntry[] | undefined;
      if (Array.isArray(entries) && entries.length > 0) {
        setTranscript((prev) => {
          const next = [...prev];
          for (const entry of entries) {
            if (entry.is_new_phrase === false && next.length > 0) {
              let matchIdx = -1;
              for (let i = next.length - 1; i >= 0; i--) {
                if (next[i].speaker === entry.speaker) {
                  matchIdx = i;
                  break;
                }
              }
              if (matchIdx >= 0) {
                next[matchIdx] = entry;
              } else {
                next.push(entry);
              }
            } else {
              next.push(entry);
            }
          }
          return next;
        });
      }
      return;
    }

    if (frame.topic === "response") {
      // Live interview hint streaming into the unified chat feed
      const text = String(p.text ?? "");
      const modelName = String(p.model_name ?? "");
      const ttft = Number(p.ttft_seconds ?? 0);
      const elapsed = Number(p.elapsed_seconds ?? 0);
      const isFinal = Boolean(p.is_final);
      // Live hints cannot be cancelled, so they must not toggle `generating`.
      const ts = frame.timestamp ?? new Date().toISOString();

      setChat((prev) => {
        const liveId = "live-response";
        const idx = prev.findIndex((m) => m.message_id === liveId);
        const updated: ChatMessage = {
          role: "assistant",
          text,
          model_name: modelName,
          timestamp: ts,
          ttft_seconds: ttft,
          elapsed_seconds: elapsed,
          cancelled: false,
          message_id: isFinal ? `resp-${ts}` : liveId,
          live: !isFinal,
        };
        if (idx >= 0) {
          const copy = [...prev];
          copy[idx] = updated;
          return copy;
        }
        return [...prev, updated];
      });
      return;
    }

    if (frame.topic === "chat") {
      const kind = String(p.type ?? "");
      if (kind === "cleared") {
        setChat([]);
        setGenerating(false);
        return;
      }
      if (kind === "error") {
        setGenerating(false);
        setErrorBanner(String(p.error ?? "Помилка генерації"));
        return;
      }
      if (kind === "message") {
        const msg: ChatMessage = {
          role: String(p.role ?? "user"),
          text: String(p.text ?? ""),
          model_name: String(p.model_name ?? ""),
          timestamp: frame.timestamp ?? new Date().toISOString(),
          ttft_seconds: 0,
          elapsed_seconds: 0,
          cancelled: false,
          message_id: String(p.message_id ?? `msg-${Date.now()}`),
        };
        setChat((prev) => {
          if (prev.some((m) => m.message_id === msg.message_id)) return prev;
          return [...prev, msg];
        });
        return;
      }
      if (kind === "chunk") {
        const msgId = String(p.message_id ?? "active-stream");
        const isFinal = Boolean(p.is_final);
        const cancelled = Boolean(p.cancelled);
        setGenerating(!isFinal && !cancelled);

        setChat((prev) => {
          const idx = prev.findIndex((m) => m.message_id === msgId);
          const nextMsg: ChatMessage = {
            role: "assistant",
            text: String(p.text ?? ""),
            model_name: String(p.model_name ?? ""),
            timestamp: frame.timestamp ?? new Date().toISOString(),
            ttft_seconds: Number(p.ttft_seconds ?? 0),
            elapsed_seconds: Number(p.elapsed_seconds ?? 0),
            cancelled,
            message_id: msgId,
          };
          if (idx >= 0) {
            const copy = [...prev];
            copy[idx] = nextMsg;
            return copy;
          }
          return [...prev, nextMsg];
        });
      }
      return;
    }

    if (frame.topic === "session") {
      const kind = String(p.type ?? "");
      if (kind === "session_cleared") {
        setTranscript([]);
        setChat([]);
        setContextFiles([]);
        setGenerating(false);
      } else if (kind === "chat_cleared") {
        setChat([]);
        setGenerating(false);
      } else if (kind === "transcript_cleared") {
        setTranscript([]);
      } else if (kind === "context_files_updated") {
        const files = p.context_files as ContextFileMeta[] | undefined;
        if (Array.isArray(files)) {
          setContextFiles(files);
        }
      }
    }
  }, []);

  useEffect(
    () => onAuthError(() => setErrorBanner(AUTH_ERROR_MESSAGE)),
    []
  );

  const { status: wsStatus } = useWebSocket({
    onEvent: handleWsEvent,
    onReconnect: () => {
      void loadState();
    },
  });

  const persistConfigPatch = useCallback(async (patch: Partial<AppConfig>) => {
    try {
      const res = await apiClient.updateConfig(patch);
      const nextCfg = "config" in res ? res.config : res;
      if (nextCfg) {
        setConfig(nextCfg);
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Помилка збереження налаштувань");
    }
  }, []);

  const handleToggleRecording = useCallback(async () => {
    try {
      if (recording) {
        const res = await apiClient.stopRecording();
        setRecording(Boolean(res.recording));
      } else {
        const res = await apiClient.startRecording();
        setRecording(Boolean(res.recording));
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Помилка керування записом");
    }
  }, [recording]);

  const handleToggleMic = async () => {
    if (!config) return;
    const nextMic = !config.mic_enabled;
    setConfig({ ...config, mic_enabled: nextMic });
    await persistConfigPatch({ mic_enabled: nextMic });
  };

  const handleToggleLive = async () => {
    if (!config) return;
    const nextLive = !config.auto_respond;
    setConfig({ ...config, auto_respond: nextLive });
    await persistConfigPatch({ auto_respond: nextLive });
  };

  /** Optimistic config patch used by the command bar popovers. */
  const handlePatchConfig = (patch: Partial<AppConfig>) => {
    setConfig((prev) => (prev ? { ...prev, ...patch } : prev));
    void persistConfigPatch(patch);
  };

  const handleToggleTheme = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setLocalTheme(next);
    handlePatchConfig({ ui_theme: next });
  };

  const handleRestartRecording = async () => {
    try {
      await apiClient.stopRecording();
      const res = await apiClient.startRecording();
      setRecording(Boolean(res.recording));
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Помилка перезапуску запису");
    }
  };

  const handleSelectPromptProfile = async (profileId: string) => {
    if (!config) return;
    const target = (config.prompt_profiles ?? []).find((p) => p.id === profileId);
    const patch: Partial<AppConfig> = {
      active_prompt_profile_id: profileId,
      ...(target
        ? {
            interview_system_prompt: target.interview_system_prompt,
            chat_system_prompt: target.chat_system_prompt,
          }
        : {}),
    };
    setConfig({ ...config, ...patch });
    await persistConfigPatch(patch);
  };

  const openSettingsSection = useCallback((section?: SettingsSection) => {
    setSettingsSection(section);
    setShowSettings(true);
  }, []);

  const openPromptProfiles = useCallback(
    (
      mode: "manage" | "create" = "manage",
      draftPrompts?: { interview_system_prompt?: string; chat_system_prompt?: string }
    ) => {
      setPromptProfilesInitialMode(mode);
      setPromptProfilesDraftPrompts(draftPrompts);
      setShowPromptProfiles(true);
    },
    []
  );

  const closePromptProfiles = useCallback(() => {
    setShowPromptProfiles(false);
    setPromptProfilesInitialMode("manage");
    setPromptProfilesDraftPrompts(undefined);
  }, []);

  const handleToggleTranscriptContext = async (next: boolean) => {
    if (!config) return;
    setConfig({ ...config, include_transcript_context: next });
    await persistConfigPatch({ include_transcript_context: next });
  };

  const handleSendChat = async (text: string) => {
    setGenerating(true);
    try {
      await apiClient.sendChat(text, config?.include_transcript_context ?? true);
    } catch (err) {
      setGenerating(false);
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося надіслати повідомлення");
    }
  };

  const handleInsertToChat = useCallback((text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setComposerInsert({ id: Date.now() + Math.random(), text: trimmed });
    requestAnimationFrame(() => {
      composerInputRef.current?.focus();
    });
  }, []);

  const handleCancelChat = useCallback(async () => {
    try {
      await apiClient.cancelChat();
      setGenerating(false);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося зупинити генерацію");
    }
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (showPromptProfiles) {
          e.preventDefault();
          closePromptProfiles();
          return;
        }
        if (showSettings) {
          e.preventDefault();
          setShowSettings(false);
          return;
        }
        if (showScalePopover) {
          e.preventDefault();
          setShowScalePopover(false);
          return;
        }
        if (generating) {
          e.preventDefault();
          void handleCancelChat();
          return;
        }
      }

      const mod = e.ctrlKey || e.metaKey;
      if (!mod || e.altKey) return;

      const key = e.key.toLowerCase();
      if (key === "k" && !e.shiftKey) {
        e.preventDefault();
        composerInputRef.current?.focus();
        return;
      }

      if (key === "r" && e.shiftKey) {
        e.preventDefault();
        void handleToggleRecording();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    showPromptProfiles,
    closePromptProfiles,
    showSettings,
    showScalePopover,
    generating,
    handleCancelChat,
    handleToggleRecording,
  ]);

  const handleRegenerate = async () => {
    setGenerating(true);
    try {
      await apiClient.regenerateChat();
    } catch (err) {
      setGenerating(false);
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося повторити генерацію");
    }
  };

  const handleClearChat = async () => {
    try {
      await apiClient.clearChat();
      setChat([]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося очистити чат");
    }
  };

  const handleClearTranscript = async () => {
    try {
      await apiClient.clearTranscript();
      setTranscript([]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося очистити транскрипт");
    }
  };

  const handleClearSession = async () => {
    try {
      await apiClient.clearSession();
      setTranscript([]);
      setChat([]);
      setContextFiles([]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося очистити сесію");
    }
  };

  const handleUploadContextFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setUploadingFiles(true);
    try {
      const res = await apiClient.uploadContextFiles(files);
      if (Array.isArray(res.context_files)) {
        setContextFiles(res.context_files);
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося завантажити файли");
    } finally {
      setUploadingFiles(false);
    }
  };

  const handleToggleContextFile = async (id: string, enabled: boolean) => {
    setContextFiles((prev) => prev.map((f) => (f.id === id ? { ...f, enabled } : f)));
    try {
      const res = await apiClient.toggleContextFile(id, enabled);
      if (Array.isArray(res.context_files)) {
        setContextFiles(res.context_files);
      }
      setErrorBanner(null);
    } catch (err) {
      setContextFiles((prev) => prev.map((f) => (f.id === id ? { ...f, enabled: !enabled } : f)));
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося оновити стан файлу");
    }
  };

  const handleRemoveContextFile = async (id: string) => {
    try {
      const res = await apiClient.removeContextFile(id);
      if (Array.isArray(res.context_files)) {
        setContextFiles(res.context_files);
      } else {
        setContextFiles((prev) => prev.filter((f) => f.id !== id));
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося видалити файл");
    }
  };

  const handleClearContextFiles = async () => {
    try {
      const res = await apiClient.clearContextFiles();
      if (Array.isArray(res.context_files)) {
        setContextFiles(res.context_files);
      } else {
        setContextFiles([]);
      }
      setErrorBanner(null);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Не вдалося очистити файли");
    }
  };

  const handleExport = async (format: "md" | "json") => {
    try {
      const { content, filename } = await apiClient.exportSession(format);
      downloadTextFile(
        filename,
        content,
        format === "json" ? "application/json;charset=utf-8" : "text/markdown;charset=utf-8"
      );
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Помилка експорту");
    }
  };

  const handleChangeScale = (key: WidgetKey, value: number) => {
    const clamped = clamp(Number(value.toFixed(2)), 0.75, 1.6);
    const next = { ...scales, [key]: clamped };
    setScales(next);
    void persistConfigPatch({ widget_scales: next });
  };

  const handleResetScales = () => {
    setScales(DEFAULT_WIDGET_SCALES);
    void persistConfigPatch({ widget_scales: DEFAULT_WIDGET_SCALES });
  };

  // Drag splitters
  const handleTranscriptSplitDrag = useCallback((deltaPx: number) => {
    const width = workspaceRef.current?.clientWidth || 1000;
    setLayoutRatios((prev) => ({
      ...prev,
      transcript_ratio: clamp(
        Number((prev.transcript_ratio + deltaPx / width).toFixed(4)),
        0.15,
        0.75
      ),
    }));
  }, []);

  const handleComposerSplitDrag = useCallback((deltaPx: number) => {
    setLayoutRatios((prev) => ({
      ...prev,
      composer_height: clamp(Math.round(prev.composer_height - deltaPx), 60, 360),
    }));
  }, []);

  const handleLogSplitDrag = useCallback((deltaPx: number) => {
    setLayoutRatios((prev) => ({
      ...prev,
      log_height: clamp(Math.round(prev.log_height - deltaPx), 80, 420),
    }));
  }, []);

  const commitLayoutRatios = useCallback(() => {
    void persistConfigPatch({ layout_ratios: layoutRatiosRef.current });
  }, [persistConfigPatch]);

  return (
    <div className="relative flex h-screen w-screen flex-col overflow-hidden bg-gemini-bg text-gemini-text">
      <CommandBar
        scale={scales.header}
        config={config}
        recording={recording}
        theme={theme}
        promptProfiles={config?.prompt_profiles ?? []}
        activePromptProfileId={config?.active_prompt_profile_id ?? ""}
        geminiModels={availableResponderModels}
        claudeModels={availableClaudeModels}
        transcriberModels={availableTranscriberModels}
        whisperStatus={statuses.whisper}
        onToggleRecording={handleToggleRecording}
        onRestartRecording={handleRestartRecording}
        onToggleLive={handleToggleLive}
        onToggleMic={handleToggleMic}
        onSelectPromptProfile={handleSelectPromptProfile}
        onOpenPromptProfiles={() => openPromptProfiles("manage")}
        onCreatePromptProfile={() => openPromptProfiles("create")}
        onPatchConfig={handlePatchConfig}
        onOpenSettings={openSettingsSection}
        onToggleTheme={handleToggleTheme}
      />

      {errorBanner && (
        <div className="flex items-center justify-between border-b border-gemini-danger/40 bg-gemini-danger/15 px-4 py-1.5 text-xs text-gemini-danger">
          <span>{errorBanner}</span>
          <button
            type="button"
            onClick={() => setErrorBanner(null)}
            className="underline hover:no-underline"
          >
            Сховати
          </button>
        </div>
      )}

      {/* Main Workspace */}
      <div className="flex min-h-0 flex-1 flex-col p-3">
        <div ref={workspaceRef} className="flex min-h-0 flex-1">
          {showTranscript && (
            <>
              <div
                style={{ width: `${layoutRatios.transcript_ratio * 100}%` }}
                className="min-w-[200px] shrink-0"
              >
                <TranscriptPane
                  scale={scales.transcript}
                  entries={transcript}
                  liveMode={config?.auto_respond ?? false}
                  onSendToChat={handleSendChat}
                  onInsertToChat={handleInsertToChat}
                  onClearTranscript={handleClearTranscript}
                  onToggleCollapsed={() => setShowTranscript(false)}
                />
              </div>
              <SplitHandle
                direction="horizontal"
                onDragDelta={handleTranscriptSplitDrag}
                onDragEnd={commitLayoutRatios}
              />
            </>
          )}
          {!showTranscript && (
            <div className="mr-2 shrink-0">
              <TranscriptPane
                scale={scales.transcript}
                entries={transcript}
                liveMode={config?.auto_respond ?? false}
                onSendToChat={handleSendChat}
                onInsertToChat={handleInsertToChat}
                onClearTranscript={handleClearTranscript}
                collapsed
                onToggleCollapsed={() => setShowTranscript(true)}
              />
            </div>
          )}

          {/* Right column: ChatPane + Composer */}
          <div className="flex min-h-0 min-w-0 flex-1 flex-col">
            <div className="min-h-0 flex-1">
              <ChatPane
                scale={scales.chat}
                messages={chat}
                generating={generating}
                onRegenerate={handleRegenerate}
                onClearChat={handleClearChat}
              />
            </div>

            <SplitHandle
              direction="vertical"
              onDragDelta={handleComposerSplitDrag}
              onDragEnd={commitLayoutRatios}
            />

            <div style={{ height: `${layoutRatios.composer_height}px` }} className="shrink-0">
              <ChatComposer
                scale={scales.composer}
                generating={generating}
                includeTranscriptContext={config?.include_transcript_context ?? true}
                onToggleTranscriptContext={handleToggleTranscriptContext}
                onSend={handleSendChat}
                onCancel={handleCancelChat}
                inputRef={composerInputRef}
                pendingInsert={composerInsert}
                contextFiles={contextFiles}
                uploadingFiles={uploadingFiles}
                onUploadFiles={handleUploadContextFiles}
                onToggleContextFile={handleToggleContextFile}
                onRemoveContextFile={handleRemoveContextFile}
                onClearContextFiles={handleClearContextFiles}
              />
            </div>
          </div>
        </div>

        {/* Hidden-by-default LogDrawer */}
        {showLogs && (
          <>
            <SplitHandle
              direction="vertical"
              onDragDelta={handleLogSplitDrag}
              onDragEnd={commitLayoutRatios}
            />
            <div style={{ height: `${layoutRatios.log_height}px` }} className="shrink-0">
              <LogDrawer
                scale={scales.logs}
                logs={logs}
                onClear={() => setLogs([])}
                onClose={() => setShowLogs(false)}
              />
            </div>
          </>
        )}
      </div>

      <StatusFooter
        statuses={statuses}
        wsStatus={wsStatus}
        logs={logs}
        showLogs={showLogs}
        onToggleLogs={() => setShowLogs((v) => !v)}
        onExport={handleExport}
        onClearSession={handleClearSession}
        showScalePopover={showScalePopover}
        onToggleScalePopover={() => setShowScalePopover((v) => !v)}
        scalePopover={
          <ScalePopover
            scales={scales}
            onChangeScale={handleChangeScale}
            onReset={handleResetScales}
            onClose={() => setShowScalePopover(false)}
          />
        }
      />

      {showSettings && config && (
        <SettingsModal
          config={config}
          inputDevices={inputDevices}
          loopbackDevices={loopbackDevices}
          availableResponderModels={availableResponderModels}
          availableClaudeModels={availableClaudeModels}
          availableTranscriberModels={availableTranscriberModels}
          initialSection={settingsSection}
          onOpenPromptProfiles={() => openPromptProfiles("manage")}
          onCreatePromptProfileFromPrompts={(prompts) => openPromptProfiles("create", prompts)}
          onSave={persistConfigPatch}
          onClose={() => {
            setShowSettings(false);
            setSettingsSection(undefined);
          }}
        />
      )}

      {showPromptProfiles && config && (
        <PromptProfilesModal
          config={config}
          initialMode={promptProfilesInitialMode}
          initialDraftPrompts={promptProfilesDraftPrompts}
          onSave={persistConfigPatch}
          onClose={closePromptProfiles}
        />
      )}
    </div>
  );
};

export default App;
