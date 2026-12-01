import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Plus,
  Save,
  Settings,
  Wifi,
  X,
} from "lucide-react";
import { apiClient } from "../api/client";
import {
  AVAILABLE_CLAUDE_MODELS,
  type AppConfig,
  type AudioDeviceInfo,
  type RemoteWhisperTestResult,
} from "../types/api";

type KeyField =
  | "gemini_api_key"
  | "anthropic_api_key"
  | "openai_api_key"
  | "remote_whisper_api_key";

export type SettingsSection ="transcription" | "ssh" | "audio" | "prompts";

const REMOTE_WHISPER_MODEL_PRESETS = [
  "large-v3-turbo",
  "large-v3",
  "distil-large-v3",
  "medium",
  "small",
];

interface SettingsModalProps {
  config: AppConfig;
  inputDevices: AudioDeviceInfo[];
  loopbackDevices: AudioDeviceInfo[];
  availableResponderModels: string[];
  availableClaudeModels?: string[];
  availableTranscriberModels: string[];
  initialSection?: SettingsSection;
  onOpenPromptProfiles?: () => void;
  onCreatePromptProfileFromPrompts?: (prompts: {
    interview_system_prompt: string;
    chat_system_prompt: string;
  }) => void;
  onSave: (patch: Partial<AppConfig>) => Promise<void>;
  onClose: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  config,
  inputDevices,
  loopbackDevices,
  availableResponderModels,
  availableClaudeModels = AVAILABLE_CLAUDE_MODELS,
  availableTranscriberModels,
  initialSection,
  onOpenPromptProfiles,
  onCreatePromptProfileFromPrompts,
  onSave,
  onClose,
}) => {
  const [draft, setDraft] = useState<AppConfig>({ ...config });
  const [customModel, setCustomModel] = useState("");
  const [showKeys, setShowKeys] = useState<Record<"gemini" | "anthropic" | "openai", boolean>>({
    gemini: false,
    anthropic: false,
    openai: false,
  });
  // Keys come back masked from the backend. Only values the user typed (or "" for an
  // explicit clear) are tracked here and sent; the masked string is never sent back.
  const [keyEdits, setKeyEdits] = useState<Partial<Record<KeyField, string>>>({});
  const setKeyEdit = (field: KeyField, value: string) =>
    setKeyEdits((prev) => ({ ...prev, [field]: value }));
  const [saving, setSaving] = useState(false);
  const [testingRemote, setTestingRemote] = useState(false);
  const [remoteTestResult, setRemoteTestResult] = useState<RemoteWhisperTestResult | null>(null);
  const [highlightedSection, setHighlightedSection] = useState<SettingsSection | null>(null);

  const transcriptionRef = useRef<HTMLDivElement | null>(null);
  const sshRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLDivElement | null>(null);
  const promptsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!initialSection) {
      setHighlightedSection(null);
      return;
    }
    const sectionRefs: Record<SettingsSection, React.RefObject<HTMLDivElement | null>> = {
      transcription: transcriptionRef,
      ssh: sshRef,
      audio: audioRef,
      prompts: promptsRef,
    };
    const timer = window.setTimeout(() => {
      sectionRefs[initialSection]?.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }, 50);
    setHighlightedSection(initialSection);
    const clearTimer = window.setTimeout(() => {
      setHighlightedSection(null);
    }, 1600);
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(clearTimer);
    };
  }, [initialSection]);

  const sectionHighlightClass = (section: SettingsSection) =>
    highlightedSection === section
      ? "ring-2 ring-gemini-accent/80 bg-gemini-accent/5 transition-all duration-300"
      : "transition-all duration-300";

  useEffect(() => {
    setDraft((prev) => ({
      ...prev,
      active_prompt_profile_id: config.active_prompt_profile_id,
      prompt_profiles: config.prompt_profiles,
      interview_system_prompt: config.interview_system_prompt,
      chat_system_prompt: config.chat_system_prompt,
    }));
  }, [
    config.active_prompt_profile_id,
    config.prompt_profiles,
    config.interview_system_prompt,
    config.chat_system_prompt,
  ]);

  const handleTestRemote = async () => {
    setTestingRemote(true);
    setRemoteTestResult(null);
    try {
      const result = await apiClient.testRemoteTranscriber({
        remote_whisper_url: draft.remote_whisper_url ?? "http://127.0.0.1:8766",
        remote_whisper_model: draft.remote_whisper_model ?? "large-v3-turbo",
        ...(keyEdits.remote_whisper_api_key !== undefined
          ? { remote_whisper_api_key: keyEdits.remote_whisper_api_key }
          : {}),
        remote_ssh_enabled: Boolean(draft.remote_ssh_enabled),
        remote_ssh_host: draft.remote_ssh_host ?? "",
        remote_ssh_port: draft.remote_ssh_port ?? 22,
        remote_ssh_local_port: draft.remote_ssh_local_port ?? 8766,
        remote_ssh_remote_port: draft.remote_ssh_remote_port ?? 8766,
        remote_ssh_dir: draft.remote_ssh_dir ?? "",
        remote_ssh_start_command: draft.remote_ssh_start_command ?? "",
      });
      setRemoteTestResult(result);
    } catch (err) {
      setRemoteTestResult({
        ok: false,
        latency_ms: null,
        error: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setTestingRemote(false);
    }
  };

  const isClaudeProvider = draft.responder_provider === "claude";
  const geminiOptions = Array.from(
    new Set([...availableResponderModels, ...(draft.gemini_responder_models ?? [])])
  );
  const claudeOptions = Array.from(
    new Set([...availableClaudeModels, ...(draft.claude_responder_models ?? [])])
  );
  const responderOptions = isClaudeProvider ? claudeOptions : geminiOptions;

  const handleResponderProviderChange = (nextProvider: string) => {
    const nextIsClaude = nextProvider === "claude";
    const nextOptions = nextIsClaude ? claudeOptions : geminiOptions;
    const currentModel = draft.active_responder_model ?? "";
    const nextActiveModel = nextOptions.includes(currentModel)
      ? currentModel
      : nextOptions[0] ?? (nextIsClaude ? "claude-sonnet-4-5" : "gemini-3.5-flash-lite");
    setDraft((prev) => ({
      ...prev,
      responder_provider: nextProvider,
      active_responder_model: nextActiveModel,
    }));
  };

  const handleAddCustomModel = () => {
    const trimmed = customModel.trim();
    if (!trimmed) return;
    setDraft((prev) => {
      if (prev.responder_provider === "claude") {
        const existing = prev.claude_responder_models ?? [];
        return {
          ...prev,
          active_responder_model: trimmed,
          claude_responder_models: existing.includes(trimmed) ? existing : [...existing, trimmed],
        };
      }
      const existing = prev.gemini_responder_models ?? [];
      return {
        ...prev,
        active_responder_model: trimmed,
        gemini_responder_models: existing.includes(trimmed) ? existing : [...existing, trimmed],
      };
    });
    setCustomModel("");
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSave({
        transcription_mode: draft.transcription_mode,
        transcription_language: draft.transcription_language,
        whisper_model_size: draft.whisper_model_size,
        remote_whisper_url: draft.remote_whisper_url,
        remote_whisper_model: draft.remote_whisper_model,
        remote_ssh_enabled: draft.remote_ssh_enabled,
        remote_ssh_host: draft.remote_ssh_host,
        remote_ssh_port: draft.remote_ssh_port,
        remote_ssh_local_port: draft.remote_ssh_local_port,
        remote_ssh_remote_port: draft.remote_ssh_remote_port,
        remote_ssh_dir: draft.remote_ssh_dir ?? "",
        remote_ssh_start_command: draft.remote_ssh_start_command ?? "",
        gemini_transcriber_model: draft.gemini_transcriber_model,
        ...keyEdits,
        responder_provider: draft.responder_provider || "gemini",
        active_responder_model: draft.active_responder_model,
        gemini_responder_models: draft.gemini_responder_models,
        claude_responder_models: draft.claude_responder_models ?? availableClaudeModels,
        speaker_device_index: draft.speaker_device_index,
        mic_device_index: draft.mic_device_index,
        energy_threshold: draft.energy_threshold,
        auto_respond: draft.auto_respond,
        include_transcript_context: draft.include_transcript_context,
        max_chat_history: draft.max_chat_history,
        interview_system_prompt: draft.interview_system_prompt,
        chat_system_prompt: draft.chat_system_prompt,
        ...(Array.isArray(draft.prompt_profiles) && draft.prompt_profiles.length > 0
          ? {
              prompt_profiles: draft.prompt_profiles.map((p) =>
                p.id === draft.active_prompt_profile_id
                  ? {
                      ...p,
                      interview_system_prompt: draft.interview_system_prompt,
                      chat_system_prompt: draft.chat_system_prompt,
                    }
                  : p
              ),
            }
          : {}),
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const apiKeyFields: Array<{
    id: "gemini" | "anthropic" | "openai";
    field: "gemini_api_key" | "anthropic_api_key" | "openai_api_key";
    label: string;
    placeholder: string;
  }> = [
    {
      id: "gemini",
      field: "gemini_api_key",
      label: "Gemini API Key",
      placeholder: "AIza...",
    },
    {
      id: "anthropic",
      field: "anthropic_api_key",
      label: "Anthropic / Claude API Key",
      placeholder: "sk-ant-...",
    },
    {
      id: "openai",
      field: "openai_api_key",
      label: "OpenAI API Key",
      placeholder: "sk-...",
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm">
      <form
        onSubmit={handleSubmit}
        className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-gemini-border bg-gemini-surface shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gemini-border/70 px-5 py-3.5">
          <div className="flex items-center gap-2 text-base font-semibold text-gemini-text">
            <Settings className="h-4 w-4 text-gemini-accent" />
            <span>Налаштування Prompter</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto p-5 text-sm">
          {/* Transcription */}
          <div
            ref={transcriptionRef}
            className={`grid grid-cols-1 gap-4 rounded-xl p-1 sm:grid-cols-2 ${sectionHighlightClass(
              "transcription"
            )}`}
          >
            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">Режим STT</span>
              <select
                value={draft.transcription_mode}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, transcription_mode: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              >
                <option value="local">Local Whisper</option>
                <option value="remote">Remote GPU (SSH / RTX 3090)</option>
                <option value="gemini">Gemini Audio</option>
                <option value="openai">OpenAI Whisper</option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">Мова транскрипції</span>
              <input
                type="text"
                value={draft.transcription_language}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, transcription_language: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              />
            </label>

            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">Модель Whisper (local)</span>
              <select
                value={draft.whisper_model_size}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, whisper_model_size: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              >
                {["tiny", "base", "small", "medium", "large-v3"].map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Модель Gemini STT
              </span>
              <select
                value={draft.gemini_transcriber_model}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, gemini_transcriber_model: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              >
                {availableTranscriberModels.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {/* Remote GPU (SSH / RTX 3090) */}
          {(draft.transcription_mode === "remote" || initialSection === "ssh") && (
            <div
              ref={sshRef}
              className={`space-y-3 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5 ${sectionHighlightClass(
                "ssh"
              )}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-gemini-accent">
                    Remote GPU (SSH / RTX 3090)
                  </span>
                  {draft.transcription_mode !== "remote" && (
                    <button
                      type="button"
                      onClick={() =>
                        setDraft((p) => ({ ...p, transcription_mode: "remote" }))
                      }
                      className="rounded-lg border border-gemini-accent/50 bg-gemini-accent/15 px-2 py-0.5 text-[11px] font-medium text-gemini-accent transition hover:bg-gemini-accent/25"
                    >
                      Увімкнути Remote GPU
                    </button>
                  )}
                </div>
                <button
                  type="button"
                  onClick={handleTestRemote}
                  disabled={testingRemote}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-3 py-1.5 text-xs font-medium text-gemini-text transition hover:bg-gemini-hover disabled:opacity-60"
                >
                  {testingRemote ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Wifi className="h-3.5 w-3.5 text-gemini-accent" />
                  )}
                  <span>
                    {testingRemote ? "Перевірка..." : "Перевірити з'єднання"}
                  </span>
                </button>
              </div>

              {remoteTestResult && (
                <div
                  className={`flex items-start gap-2 rounded-xl border px-3 py-2 text-xs ${
                    remoteTestResult.ok
                      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                      : "border-rose-500/40 bg-rose-500/10 text-rose-300"
                  }`}
                >
                  {remoteTestResult.ok ? (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  ) : (
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  )}
                  <div className="space-y-0.5">
                    {remoteTestResult.ok ? (
                      <div>
                        <span className="font-medium">З&apos;єднано</span>
                        {remoteTestResult.gpu_name ? ` · ${remoteTestResult.gpu_name}` : ""}
                        {remoteTestResult.device && !remoteTestResult.gpu_name
                          ? ` · ${remoteTestResult.device}`
                          : ""}
                        {remoteTestResult.model ? ` · ${remoteTestResult.model}` : ""}
                        {remoteTestResult.latency_ms !== null &&
                        remoteTestResult.latency_ms !== undefined
                          ? ` · ${remoteTestResult.latency_ms} ms`
                          : ""}
                      </div>
                    ) : (
                      <div>{remoteTestResult.error || "Помилка з'єднання"}</div>
                    )}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">Server URL</span>
                  <input
                    type="text"
                    value={draft.remote_whisper_url ?? "http://127.0.0.1:8766"}
                    onChange={(e) =>
                      setDraft((p) => ({ ...p, remote_whisper_url: e.target.value }))
                    }
                    placeholder="http://127.0.0.1:8766"
                    className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                  />
                </label>

                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">
                    API Token (необов&apos;язково)
                  </span>
                  <input
                    type="password"
                    value={keyEdits.remote_whisper_api_key ?? ""}
                    onChange={(e) => setKeyEdit("remote_whisper_api_key", e.target.value)}
                    placeholder={
                      keyEdits.remote_whisper_api_key === ""
                        ? "Буде очищено"
                        : config.remote_whisper_api_key || "Bearer token..."
                    }
                    autoComplete="off"
                    className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                  />
                  {config.remote_whisper_api_key ? (
                    <button
                      type="button"
                      onClick={() => setKeyEdit("remote_whisper_api_key", "")}
                      className="text-[11px] text-gemini-muted underline hover:text-gemini-text"
                    >
                      Clear
                    </button>
                  ) : null}
                </label>

                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">
                    Remote Whisper Model (пресети)
                  </span>
                  <select
                    value={
                      REMOTE_WHISPER_MODEL_PRESETS.includes(
                        draft.remote_whisper_model ?? "large-v3-turbo"
                      )
                        ? draft.remote_whisper_model ?? "large-v3-turbo"
                        : "__custom__"
                    }
                    onChange={(e) => {
                      if (e.target.value !== "__custom__") {
                        setDraft((p) => ({ ...p, remote_whisper_model: e.target.value }));
                      }
                    }}
                    className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                  >
                    {REMOTE_WHISPER_MODEL_PRESETS.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                    <option value="__custom__">Власна модель...</option>
                  </select>
                </label>

                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">
                    Назва моделі (або власна)
                  </span>
                  <input
                    type="text"
                    value={draft.remote_whisper_model ?? "large-v3-turbo"}
                    onChange={(e) =>
                      setDraft((p) => ({ ...p, remote_whisper_model: e.target.value }))
                    }
                    placeholder="large-v3-turbo"
                    className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                  />
                </label>
              </div>

              <div className="space-y-3 border-t border-gemini-border/50 pt-3">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={Boolean(draft.remote_ssh_enabled)}
                    onChange={(e) =>
                      setDraft((p) => ({ ...p, remote_ssh_enabled: e.target.checked }))
                    }
                    className="h-4 w-4 accent-gemini-accent"
                  />
                  <span className="text-xs font-medium text-gemini-text">
                    Auto-SSH Tunnel (автоматичний ssh -N -L тунель)
                  </span>
                </label>

                {draft.remote_ssh_enabled && (
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                    <label className="space-y-1 sm:col-span-2">
                      <span className="text-xs font-medium text-gemini-muted">SSH Host</span>
                      <input
                        type="text"
                        value={draft.remote_ssh_host ?? ""}
                        onChange={(e) =>
                          setDraft((p) => ({ ...p, remote_ssh_host: e.target.value }))
                        }
                        placeholder="user@192.168.1.50"
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>

                    <label className="space-y-1">
                      <span className="text-xs font-medium text-gemini-muted">SSH Port</span>
                      <input
                        type="number"
                        min={1}
                        max={65535}
                        value={draft.remote_ssh_port ?? 22}
                        onChange={(e) =>
                          setDraft((p) => ({
                            ...p,
                            remote_ssh_port: Math.max(1, Number(e.target.value) || 22),
                          }))
                        }
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>

                    <label className="space-y-1">
                      <span className="text-xs font-medium text-gemini-muted">Local Port</span>
                      <input
                        type="number"
                        min={1}
                        max={65535}
                        value={draft.remote_ssh_local_port ?? 8766}
                        onChange={(e) =>
                          setDraft((p) => ({
                            ...p,
                            remote_ssh_local_port: Math.max(1, Number(e.target.value) || 8766),
                          }))
                        }
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>

                    <label className="space-y-1">
                      <span className="text-xs font-medium text-gemini-muted">Remote Port</span>
                      <input
                        type="number"
                        min={1}
                        max={65535}
                        value={draft.remote_ssh_remote_port ?? 8766}
                        onChange={(e) =>
                          setDraft((p) => ({
                            ...p,
                            remote_ssh_remote_port: Math.max(1, Number(e.target.value) || 8766),
                          }))
                        }
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>

                    <label className="space-y-1 sm:col-span-4">
                      <span className="text-xs font-medium text-gemini-muted">
                        Remote Working Dir (необов&apos;язково)
                      </span>
                      <input
                        type="text"
                        value={draft.remote_ssh_dir ?? ""}
                        onChange={(e) =>
                          setDraft((p) => ({ ...p, remote_ssh_dir: e.target.value }))
                        }
                        placeholder="E:\prompter-remote"
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>

                    <label className="space-y-1 sm:col-span-4">
                      <span className="text-xs font-medium text-gemini-muted">
                        Remote Start Command (необов&apos;язково)
                      </span>
                      <input
                        type="text"
                        value={draft.remote_ssh_start_command ?? ""}
                        onChange={(e) =>
                          setDraft((p) => ({ ...p, remote_ssh_start_command: e.target.value }))
                        }
                        placeholder="C:\path\to\code\python\tools\PrompterRemoteSTT\start_server.bat"
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                      />
                    </label>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Responder Provider & Model */}
          <div className="space-y-3 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block space-y-1">
                <span className="text-xs font-medium text-gemini-muted">
                  Провайдер AI-відповідей
                </span>
                <select
                  value={draft.responder_provider || "gemini"}
                  onChange={(e) => handleResponderProviderChange(e.target.value)}
                  className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                >
                  <option value="gemini">Gemini</option>
                  <option value="claude">Claude</option>
                </select>
              </label>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-gemini-muted">
                  {isClaudeProvider
                    ? "Активна модель Claude для відповідей"
                    : "Активна модель Gemini для відповідей"}
                </span>
                <select
                  value={draft.active_responder_model || responderOptions[0] || ""}
                  onChange={(e) =>
                    setDraft((p) => ({ ...p, active_responder_model: e.target.value }))
                  }
                  className="w-full rounded-xl border border-gemini-border bg-gemini-surface px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                >
                  {responderOptions.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="flex gap-2">
              <input
                type="text"
                value={customModel}
                onChange={(e) => setCustomModel(e.target.value)}
                placeholder={
                  isClaudeProvider
                    ? "Додати власну модель Claude (напр. claude-sonnet-4-5)..."
                    : "Додати власну модель Gemini (напр. gemini-2.5-pro)..."
                }
                className="flex-1 rounded-xl border border-gemini-border bg-gemini-surface px-3 py-1.5 text-xs text-gemini-text placeholder-gemini-muted outline-none focus:border-gemini-accent"
              />
              <button
                type="button"
                onClick={handleAddCustomModel}
                className="rounded-xl border border-gemini-border bg-gemini-elevated px-3 py-1.5 text-xs text-gemini-text transition hover:bg-gemini-hover"
              >
                Додати
              </button>
            </div>
          </div>

          {/* API Keys */}
          <div className="space-y-3 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5">
            <div className="flex items-center gap-2">
              <KeyRound className="h-3.5 w-3.5 text-gemini-accent" />
              <span className="text-xs font-semibold uppercase tracking-wide text-gemini-accent">
                API-ключі (AI моделі)
              </span>
            </div>
            <p className="text-[11px] text-gemini-muted">
              Якщо поле порожнє, використовується ключ із keys.py або змінних середовища.
            </p>
            <div className="grid grid-cols-1 gap-3">
              {apiKeyFields.map(({ id, field, label, placeholder }) => {
                const visible = showKeys[id];
                return (
                  <label key={field} className="block space-y-1">
                    <span className="text-xs font-medium text-gemini-muted">{label}</span>
                    <div className="relative flex items-center">
                      <input
                        type={visible ? "text" : "password"}
                        value={keyEdits[field] ?? ""}
                        onChange={(e) => setKeyEdit(field, e.target.value)}
                        placeholder={
                          keyEdits[field] === ""
                            ? "Буде очищено"
                            : config[field]
                              ? `${config[field]} (set)`
                              : placeholder
                        }
                        autoComplete="off"
                        className="w-full rounded-xl border border-gemini-border bg-gemini-surface py-2 pl-3 pr-10 text-gemini-text placeholder-gemini-muted/60 outline-none focus:border-gemini-accent"
                      />
                      <button
                        type="button"
                        onClick={() =>
                          setShowKeys((prev) => ({ ...prev, [id]: !prev[id] }))
                        }
                        aria-label={visible ? `Сховати ${label}` : `Показати ${label}`}
                        className="absolute right-2 rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
                      >
                        {visible ? (
                          <EyeOff className="h-4 w-4" />
                        ) : (
                          <Eye className="h-4 w-4" />
                        )}
                      </button>
                      {config[field] ? (
                        <button
                          type="button"
                          onClick={() => setKeyEdit(field, "")}
                          className="ml-2 shrink-0 rounded-lg px-2 py-1 text-[11px] text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
                        >
                          Clear
                        </button>
                      ) : null}
                    </div>
                  </label>
                );
              })}
            </div>
          </div>

          {/* Audio Devices */}
          <div
            ref={audioRef}
            className={`grid grid-cols-1 gap-4 rounded-xl p-1 sm:grid-cols-2 ${sectionHighlightClass(
              "audio"
            )}`}
          >
            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Системний звук (Loopback)
              </span>
              <select
                value={draft.speaker_device_index ?? ""}
                onChange={(e) =>
                  setDraft((p) => ({
                    ...p,
                    speaker_device_index: e.target.value === "" ? null : Number(e.target.value),
                  }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              >
                <option value="">За замовчуванням</option>
                {loopbackDevices.map((d) => (
                  <option key={d.index} value={d.index}>
                    [{d.index}] {d.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">Мікрофон</span>
              <select
                value={draft.mic_device_index ?? ""}
                onChange={(e) =>
                  setDraft((p) => ({
                    ...p,
                    mic_device_index: e.target.value === "" ? null : Number(e.target.value),
                  }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              >
                <option value="">За замовчуванням</option>
                {inputDevices.map((d) => (
                  <option key={d.index} value={d.index}>
                    [{d.index}] {d.name}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {/* Audio Sensitivity */}
          <div className="space-y-2 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-gemini-muted">
                Чутливість аудіо (Energy Threshold)
              </span>
              <input
                type="number"
                min={100}
                max={4000}
                step={50}
                value={draft.energy_threshold}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setDraft((p) => ({
                    ...p,
                    energy_threshold: Number.isFinite(val)
                      ? Math.min(4000, Math.max(100, val))
                      : 1000,
                  }));
                }}
                className="w-24 rounded-lg border border-gemini-border bg-gemini-surface px-2.5 py-1 text-right text-xs text-gemini-text outline-none focus:border-gemini-accent"
              />
            </div>
            <input
              type="range"
              min={100}
              max={4000}
              step={50}
              value={draft.energy_threshold}
              onChange={(e) =>
                setDraft((p) => ({
                  ...p,
                  energy_threshold: Number(e.target.value),
                }))
              }
              className="w-full accent-gemini-accent"
            />
            <div className="flex justify-between text-[11px] text-gemini-muted">
              <span>100 (чутливий)</span>
              <span>4000 (тихий фон)</span>
            </div>
          </div>

          {/* Chat & behavior */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="flex items-center gap-2 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 px-3 py-2.5">
              <input
                type="checkbox"
                checked={draft.auto_respond}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, auto_respond: e.target.checked }))
                }
                className="h-4 w-4 accent-gemini-accent"
              />
              <span className="text-gemini-text">Авто-підказки під час інтерв&apos;ю</span>
            </label>

            <label className="space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Макс. повідомлень у контексті чату
              </span>
              <input
                type="number"
                min={2}
                max={100}
                value={draft.max_chat_history}
                onChange={(e) =>
                  setDraft((p) => ({
                    ...p,
                    max_chat_history: Math.max(2, Number(e.target.value) || 20),
                  }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
              />
            </label>
          </div>

          {/* Prompts */}
          <div
            ref={promptsRef}
            className={`space-y-3 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5 ${sectionHighlightClass(
              "prompts"
            )}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs">
                <span className="text-gemini-muted">Активний профіль:</span>
                <span className="rounded-full border border-gemini-accent/40 bg-gemini-accent/15 px-2.5 py-0.5 font-medium text-gemini-accent">
                  {(draft.prompt_profiles ?? []).find(
                    (p) => p.id === draft.active_prompt_profile_id
                  )?.name || "Власний"}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {onCreatePromptProfileFromPrompts && (
                  <button
                    type="button"
                    onClick={() =>
                      onCreatePromptProfileFromPrompts({
                        interview_system_prompt: draft.interview_system_prompt,
                        chat_system_prompt: draft.chat_system_prompt,
                      })
                    }
                    className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-accent/50 bg-gemini-accent/15 px-3 py-1.5 text-xs font-medium text-gemini-accent transition hover:bg-gemini-accent/25"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Зберегти як профіль</span>
                  </button>
                )}
                {onOpenPromptProfiles && (
                  <button
                    type="button"
                    onClick={onOpenPromptProfiles}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-3 py-1.5 text-xs font-medium text-gemini-text transition hover:bg-gemini-hover"
                  >
                    <BookOpen className="h-3.5 w-3.5 text-gemini-accent" />
                    <span>Профілі промптів</span>
                  </button>
                )}
              </div>
            </div>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Системний промпт інтерв&apos;ю
              </span>
              <textarea
                rows={3}
                value={draft.interview_system_prompt}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, interview_system_prompt: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg p-2.5 text-xs text-gemini-text outline-none focus:border-gemini-accent"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Системний промпт чату
              </span>
              <textarea
                rows={3}
                value={draft.chat_system_prompt}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, chat_system_prompt: e.target.value }))
                }
                className="w-full rounded-xl border border-gemini-border bg-gemini-bg p-2.5 text-xs text-gemini-text outline-none focus:border-gemini-accent"
              />
            </label>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2 border-t border-gemini-border/70 px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-gemini-border bg-gemini-elevated px-4 py-2 text-sm text-gemini-text transition hover:bg-gemini-hover"
          >
            Скасувати
          </button>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gemini-accent px-4 py-2 text-sm font-medium text-gemini-bg transition hover:bg-gemini-accentHover disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? "Збереження..." : "Зберегти"}</span>
          </button>
        </div>
      </form>
    </div>
  );
};
