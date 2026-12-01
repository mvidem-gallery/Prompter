import React, { useEffect, useState } from "react";
import {
  AudioLines,
  BookOpen,
  Check,
  Mic,
  MicOff,
  Moon,
  Play,
  Radio,
  Settings,
  Sparkles,
  Square,
  Sun,
  UserRound,
} from "lucide-react";
import { apiClient } from "../api/client";
import type { AppConfig, PromptProfile, RemoteWhisperTestResult, StatusInfo } from "../types/api";
import { CHIP_BASE, CHIP_IDLE, Popover } from "./Popover";
import type { SettingsSection } from "./SettingsModal";

export const REMOTE_WHISPER_MODEL_PRESETS = [
  "large-v3-turbo",
  "large-v3",
  "distil-large-v3",
  "medium",
  "small",
];

export const LOCAL_WHISPER_SIZES = [
  "tiny",
  "base",
  "small",
  "medium",
  "large-v3",
  "large-v3-turbo",
];

export const STT_MACHINES: { id: string; label: string }[] = [
  { id: "local", label: "Local" },
  { id: "remote", label: "Remote" },
  { id: "gemini", label: "Gemini" },
  { id: "openai", label: "OpenAI" },
];

export const OPENAI_STT_MODEL = "whisper-1";

export type Theme = "dark" | "light";

export function sttMachineLabel(mode: string): string {
  return STT_MACHINES.find((m) => m.id === mode)?.label ?? (mode || "Local");
}

export function sttModelFor(config: AppConfig | null): string {
  const mode = config?.transcription_mode ?? "local";
  if (mode === "remote") return config?.remote_whisper_model || "large-v3-turbo";
  if (mode === "gemini") return config?.gemini_transcriber_model || "gemini";
  if (mode === "openai") return OPENAI_STT_MODEL;
  return config?.whisper_model_size || "base";
}

function sttSignature(config: AppConfig | null): string {
  return `${config?.transcription_mode ?? "local"}|${sttModelFor(config)}`;
}

export function formatElapsed(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return s >= 3600 ? `${Math.floor(s / 3600)}:${mm}:${ss}` : `${mm}:${ss}`;
}

/** Elapsed seconds since recording started (client-side); resets when recording stops. */
function useRecordingTimer(recording: boolean): number {
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!recording) {
      setStartedAt(null);
      return;
    }
    const t0 = Date.now();
    setStartedAt(t0);
    setNow(t0);
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [recording]);
  return recording && startedAt !== null ? (now - startedAt) / 1000 : 0;
}

interface CommandBarProps {
  scale: number;
  config: AppConfig | null;
  recording: boolean;
  theme: Theme;
  promptProfiles: PromptProfile[];
  activePromptProfileId: string;
  geminiModels: string[];
  claudeModels: string[];
  transcriberModels: string[];
  whisperStatus?: StatusInfo;
  onToggleRecording: () => void;
  onRestartRecording: () => Promise<void> | void;
  onToggleLive: () => void;
  onToggleMic: () => void;
  onSelectPromptProfile: (profileId: string) => void;
  onOpenPromptProfiles: () => void;
  onCreatePromptProfile: () => void;
  onPatchConfig: (patch: Partial<AppConfig>) => void;
  onOpenSettings: (section?: SettingsSection) => void;
  onToggleTheme: () => void;
}

const SEGMENT_BASE =
  "flex-1 rounded-lg px-2.5 py-1 text-[0.85em] font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-gemini-accent";

const Segmented: React.FC<{
  label: string;
  options: { id: string; label: string }[];
  value: string;
  onChange: (id: string) => void;
}> = ({ label, options, value, onChange }) => (
  <div
    role="radiogroup"
    aria-label={label}
    className="flex gap-1 rounded-xl border border-gemini-border bg-gemini-bg p-1"
  >
    {options.map((o) => (
      <button
        key={o.id}
        type="button"
        role="radio"
        aria-checked={value === o.id}
        onClick={() => onChange(o.id)}
        className={`${SEGMENT_BASE} ${
          value === o.id
            ? "bg-gemini-accent text-gemini-bg"
            : "text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
        }`}
      >
        {o.label}
      </button>
    ))}
  </div>
);

const OptionList: React.FC<{
  label: string;
  options: string[];
  value: string;
  onSelect: (v: string) => void;
  labels?: Record<string, string>;
}> = ({ label, options, value, onSelect, labels }) => (
  <div role="radiogroup" aria-label={label} className="max-h-48 space-y-0.5 overflow-y-auto">
    {options.map((m) => (
      <button
        key={m}
        type="button"
        role="radio"
        aria-checked={value === m}
        onClick={() => onSelect(m)}
        className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-[0.85em] transition hover:bg-gemini-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-gemini-accent ${
          value === m ? "text-gemini-accent" : "text-gemini-text"
        }`}
      >
        <span className="truncate">{labels?.[m] ?? m}</span>
        {value === m && <Check className="h-3.5 w-3.5 shrink-0" />}
      </button>
    ))}
  </div>
);

/** Text input that commits on Enter / blur. */
const CommitInput: React.FC<{
  label: string;
  value: string;
  placeholder?: string;
  onCommit: (v: string) => void;
}> = ({ label, value, placeholder, onCommit }) => {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  const commit = () => {
    const v = draft.trim();
    if (v && v !== value) onCommit(v);
    else setDraft(value);
  };
  return (
    <input
      type="text"
      aria-label={label}
      value={draft}
      placeholder={placeholder}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          commit();
        }
      }}
      className="w-full rounded-lg border border-gemini-border bg-gemini-bg px-2.5 py-1.5 text-[0.85em] text-gemini-text outline-none placeholder:text-gemini-muted focus:border-gemini-accent"
    />
  );
};

const FieldLabel: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="mb-1 mt-3 text-[0.75em] font-medium uppercase tracking-wide text-gemini-muted first:mt-0">
    {children}
  </div>
);

export const CommandBar: React.FC<CommandBarProps> = ({
  scale,
  config,
  recording,
  theme,
  promptProfiles,
  activePromptProfileId,
  geminiModels,
  claudeModels,
  transcriberModels,
  whisperStatus,
  onToggleRecording,
  onRestartRecording,
  onToggleLive,
  onToggleMic,
  onSelectPromptProfile,
  onOpenPromptProfiles,
  onCreatePromptProfile,
  onPatchConfig,
  onOpenSettings,
  onToggleTheme,
}) => {
  const elapsed = useRecordingTimer(recording);
  const liveMode = config?.auto_respond ?? false;
  const micEnabled = config?.mic_enabled ?? false;

  // --- STT ---
  const sttMode = config?.transcription_mode ?? "local";
  const sttModel = sttModelFor(config);
  const currentSig = sttSignature(config);
  const [appliedSig, setAppliedSig] = useState(currentSig);
  const [restarting, setRestarting] = useState(false);
  useEffect(() => {
    // Remember what the running recording was started with.
    if (recording) setAppliedSig(currentSig);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recording]);
  const needsRestart = recording && appliedSig !== currentSig;

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<RemoteWhisperTestResult | null>(null);

  const handleRestart = async () => {
    setRestarting(true);
    try {
      await onRestartRecording();
      setAppliedSig(currentSig);
    } finally {
      setRestarting(false);
    }
  };

  const handleTestRemote = async () => {
    if (!config) return;
    setTesting(true);
    try {
      const result = await apiClient.testRemoteTranscriber({
        remote_whisper_url: config.remote_whisper_url ?? "http://127.0.0.1:8766",
        remote_whisper_model: config.remote_whisper_model ?? "large-v3-turbo",
        remote_ssh_enabled: Boolean(config.remote_ssh_enabled),
        remote_ssh_host: config.remote_ssh_host ?? "",
        remote_ssh_port: config.remote_ssh_port ?? 22,
        remote_ssh_local_port: config.remote_ssh_local_port ?? 8766,
        remote_ssh_remote_port: config.remote_ssh_remote_port ?? 8766,
        remote_ssh_dir: config.remote_ssh_dir ?? "",
        remote_ssh_start_command: config.remote_ssh_start_command ?? "",
      });
      setTestResult(result);
    } catch (err) {
      setTestResult({
        ok: false,
        latency_ms: null,
        error: err instanceof Error ? err.message : "Помилка перевірки з'єднання",
      });
    } finally {
      setTesting(false);
    }
  };

  const remoteStatusText = testResult
    ? testResult.ok
      ? `Підключено${testResult.latency_ms != null ? ` · ${Math.round(testResult.latency_ms)} мс` : ""}${
          testResult.model ? ` · ${testResult.model}` : ""
        }`
      : `Помилка: ${testResult.error ?? "немає зв'язку"}`
    : whisperStatus?.text || "Статус невідомий";
  const remoteStatusOk = testResult ? testResult.ok : whisperStatus?.kind === "ok";

  // --- AI ---
  const provider = config?.responder_provider === "claude" ? "claude" : "gemini";
  const isClaude = provider === "claude";
  const optionsFor = (p: "gemini" | "claude"): string[] =>
    Array.from(
      new Set(
        p === "claude"
          ? [...(config?.claude_responder_models ?? []), ...claudeModels]
          : [...(config?.gemini_responder_models ?? []), ...geminiModels]
      )
    );
  const modelChoices = optionsFor(provider);
  const activeModel =
    config?.active_responder_model ||
    modelChoices[0] ||
    (isClaude ? "claude-sonnet-4-5" : "gemini-3.5-flash-lite");

  /** Same rule as SettingsModal.handleResponderProviderChange: active model must belong to the provider. */
  const handleProviderChange = (nextProvider: string) => {
    const nextIsClaude = nextProvider === "claude";
    const nextOptions = optionsFor(nextIsClaude ? "claude" : "gemini");
    const current = config?.active_responder_model ?? "";
    const nextActive = nextOptions.includes(current)
      ? current
      : nextOptions[0] ?? (nextIsClaude ? "claude-sonnet-4-5" : "gemini-3.5-flash-lite");
    onPatchConfig({ responder_provider: nextProvider, active_responder_model: nextActive });
  };

  const activeProfile = promptProfiles.find((p) => p.id === activePromptProfileId);

  const toggleChip = (on: boolean) =>
    `${CHIP_BASE} ${
      on
        ? "border-gemini-success/60 bg-gemini-success/15 text-gemini-success hover:bg-gemini-success/25"
        : "border-gemini-border bg-gemini-surface text-gemini-muted hover:bg-gemini-hover hover:text-gemini-text"
    }`;

  return (
    <header
      style={{ fontSize: `${14 * scale}px` }}
      className="relative z-40 flex shrink-0 flex-wrap items-center gap-2 border-b border-gemini-border/70 bg-gemini-surface px-3 py-2"
      aria-label="Командна панель"
    >
      <div className="mr-1 hidden items-center gap-1.5 text-gemini-accent lg:flex" aria-hidden="true">
        <Sparkles className="h-4 w-4" />
      </div>

      {/* REC + timer */}
      <button
        type="button"
        onClick={onToggleRecording}
        aria-pressed={recording}
        aria-label={recording ? "Зупинити запис" : "Почати запис"}
        title={`${recording ? "Зупинити запис" : "Почати запис"} (Ctrl+Shift+R)`}
        className={`${CHIP_BASE} ${
          recording
            ? "border-gemini-danger/70 bg-gemini-danger/20 text-gemini-danger hover:bg-gemini-danger/30"
            : "border-gemini-accent bg-gemini-accent text-gemini-bg hover:bg-gemini-accentHover"
        }`}
      >
        {recording ? (
          <>
            <span className="h-2 w-2 animate-pulse rounded-full bg-gemini-danger" aria-hidden="true" />
            <span>REC</span>
            <span className="font-mono tabular-nums" data-testid="rec-timer">
              {formatElapsed(elapsed)}
            </span>
            <Square className="h-3 w-3 fill-current" aria-hidden="true" />
          </>
        ) : (
          <>
            <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
            <span>REC</span>
          </>
        )}
      </button>

      <button
        type="button"
        role="switch"
        aria-checked={liveMode}
        onClick={onToggleLive}
        className={toggleChip(liveMode)}
        title="Автоматичні Live-відповіді під час транскрипції"
      >
        <Radio className={`h-3.5 w-3.5 ${liveMode ? "animate-pulse" : ""}`} aria-hidden="true" />
        <span>Live</span>
        <span aria-hidden="true">{liveMode ? "◉" : "○"}</span>
      </button>

      <button
        type="button"
        role="switch"
        aria-checked={micEnabled}
        onClick={onToggleMic}
        className={toggleChip(micEnabled)}
        title="Увімкнути/вимкнути мікрофон"
      >
        {micEnabled ? (
          <Mic className="h-3.5 w-3.5" aria-hidden="true" />
        ) : (
          <MicOff className="h-3.5 w-3.5" aria-hidden="true" />
        )}
        <span>Mic</span>
        <span aria-hidden="true">{micEnabled ? "◉" : "○"}</span>
      </button>

      <span className="mx-1 hidden h-6 w-px bg-gemini-border sm:block" aria-hidden="true" />

      {/* Profile */}
      <Popover
        ariaLabel="Профіль промптів"
        title="Профіль промптів"
        triggerClassName={`${CHIP_BASE} ${CHIP_IDLE} max-w-[200px]`}
        panelClassName="w-72"
        trigger={
          <>
            <UserRound className="h-3.5 w-3.5 text-gemini-accent" aria-hidden="true" />
            <span className="truncate">{activeProfile?.name ?? "Профіль"}</span>
            <span aria-hidden="true">▾</span>
          </>
        }
      >
        {(close) => (
          <div>
            <FieldLabel>Профіль промптів</FieldLabel>
            <OptionList
              label="Профілі промптів"
              options={promptProfiles.map((p) => p.id)}
              labels={Object.fromEntries(promptProfiles.map((p) => [p.id, p.name]))}
              value={activePromptProfileId}
              onSelect={(id) => onSelectPromptProfile(id)}
            />
            <div className="mt-2 flex gap-2 border-t border-gemini-border/60 pt-2">
              <button
                type="button"
                onClick={() => {
                  close();
                  onOpenPromptProfiles();
                }}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1.5 text-[0.85em] hover:bg-gemini-hover"
              >
                <BookOpen className="h-3.5 w-3.5 text-gemini-accent" aria-hidden="true" />
                Керувати…
              </button>
              <button
                type="button"
                onClick={() => {
                  close();
                  onCreatePromptProfile();
                }}
                className="inline-flex flex-1 items-center justify-center rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1.5 text-[0.85em] hover:bg-gemini-hover"
              >
                Новий профіль
              </button>
            </div>
          </div>
        )}
      </Popover>

      {/* STT */}
      <Popover
        ariaLabel="Налаштування STT"
        title="Розпізнавання мови (STT)"
        triggerClassName={`${CHIP_BASE} ${CHIP_IDLE} max-w-[260px]`}
        panelClassName="w-80"
        trigger={
          <>
            <AudioLines className="h-3.5 w-3.5 text-gemini-accent" aria-hidden="true" />
            <span className="truncate">
              STT: {sttMachineLabel(sttMode)} · {sttModel}
            </span>
            <span aria-hidden="true">▾</span>
          </>
        }
      >
        {(close) => (
          <div>
            <FieldLabel>Машина</FieldLabel>
            <Segmented
              label="Машина розпізнавання"
              options={STT_MACHINES}
              value={sttMode}
              onChange={(id) => onPatchConfig({ transcription_mode: id })}
            />

            <FieldLabel>Модель</FieldLabel>
            {sttMode === "local" && (
              <OptionList
                label="Локальна модель Whisper"
                options={LOCAL_WHISPER_SIZES}
                value={config?.whisper_model_size ?? "base"}
                onSelect={(v) => onPatchConfig({ whisper_model_size: v })}
              />
            )}
            {sttMode === "remote" && (
              <div className="space-y-1.5">
                <OptionList
                  label="Віддалена модель Whisper"
                  options={REMOTE_WHISPER_MODEL_PRESETS}
                  value={config?.remote_whisper_model ?? "large-v3-turbo"}
                  onSelect={(v) => onPatchConfig({ remote_whisper_model: v })}
                />
                <CommitInput
                  label="Власна віддалена модель"
                  placeholder="Власна модель…"
                  value={config?.remote_whisper_model ?? ""}
                  onCommit={(v) => onPatchConfig({ remote_whisper_model: v })}
                />
              </div>
            )}
            {sttMode === "gemini" && (
              <OptionList
                label="Модель Gemini для транскрипції"
                options={Array.from(
                  new Set([
                    ...(config?.gemini_transcriber_model ? [config.gemini_transcriber_model] : []),
                    ...transcriberModels,
                  ])
                )}
                value={config?.gemini_transcriber_model ?? ""}
                onSelect={(v) => onPatchConfig({ gemini_transcriber_model: v })}
              />
            )}
            {sttMode === "openai" && (
              <p className="rounded-lg bg-gemini-elevated px-2.5 py-1.5 text-[0.85em] text-gemini-muted">
                {OPENAI_STT_MODEL}
              </p>
            )}

            <FieldLabel>Мова</FieldLabel>
            <CommitInput
              label="Мова транскрипції"
              placeholder="uk, en, auto…"
              value={config?.transcription_language ?? ""}
              onCommit={(v) => onPatchConfig({ transcription_language: v })}
            />

            {sttMode === "remote" && (
              <div className="mt-3 space-y-2 border-t border-gemini-border/60 pt-2">
                <div
                  role="status"
                  className={`flex items-center gap-2 text-[0.85em] ${
                    remoteStatusOk ? "text-gemini-success" : "text-gemini-muted"
                  }`}
                >
                  <span
                    className={`h-2 w-2 shrink-0 rounded-full ${
                      remoteStatusOk ? "bg-gemini-success" : "bg-gemini-muted"
                    }`}
                    aria-hidden="true"
                  />
                  <span className="break-words">{remoteStatusText}</span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleTestRemote()}
                  disabled={testing}
                  className="w-full rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1.5 text-[0.85em] hover:bg-gemini-hover disabled:opacity-60"
                >
                  {testing ? "Перевірка…" : "Тест з'єднання"}
                </button>
              </div>
            )}

            {needsRestart && (
              <div className="mt-3 rounded-lg border border-gemini-warn/50 bg-gemini-warn/10 p-2">
                <p className="mb-1.5 text-[0.8em] text-gemini-warn">
                  Зміна набуде чинності після перезапуску запису.
                </p>
                <button
                  type="button"
                  onClick={() => void handleRestart()}
                  disabled={restarting}
                  className="w-full rounded-lg bg-gemini-accent px-2 py-1.5 text-[0.85em] font-medium text-gemini-bg hover:bg-gemini-accentHover disabled:opacity-60"
                >
                  {restarting ? "Перезапуск…" : "Застосувати й перезапустити запис"}
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => {
                close();
                onOpenSettings(sttMode === "remote" ? "ssh" : "transcription");
              }}
              className="mt-3 text-[0.85em] text-gemini-accent underline-offset-2 hover:underline"
            >
              Детальні налаштування…
            </button>
          </div>
        )}
      </Popover>

      {/* AI */}
      <Popover
        ariaLabel="Налаштування AI"
        title="Модель для відповідей"
        triggerClassName={`${CHIP_BASE} ${CHIP_IDLE} max-w-[260px]`}
        panelClassName="w-80"
        trigger={
          <>
            <Sparkles className="h-3.5 w-3.5 text-gemini-purple" aria-hidden="true" />
            <span className="truncate">AI: {activeModel}</span>
            <span aria-hidden="true">▾</span>
          </>
        }
      >
        <div>
          <FieldLabel>Провайдер</FieldLabel>
          <Segmented
            label="Провайдер AI"
            options={[
              { id: "gemini", label: "Gemini" },
              { id: "claude", label: "Claude" },
            ]}
            value={provider}
            onChange={handleProviderChange}
          />
          <FieldLabel>{isClaude ? "Модель Claude" : "Модель Gemini"}</FieldLabel>
          <OptionList
            label="Модель для відповідей"
            options={modelChoices}
            value={activeModel}
            onSelect={(v) => onPatchConfig({ active_responder_model: v })}
          />
          <FieldLabel>Власна модель</FieldLabel>
          <CommitInput
            label="Власна модель"
            placeholder={isClaude ? "claude-…" : "gemini-…"}
            value=""
            onCommit={(v) => onPatchConfig({ active_responder_model: v })}
          />
        </div>
      </Popover>

      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={theme === "dark" ? "Увімкнути світлу тему" : "Увімкнути темну тему"}
          title={theme === "dark" ? "Світла тема" : "Темна тема"}
          className={`${CHIP_BASE} ${CHIP_IDLE}`}
        >
          {theme === "dark" ? (
            <Sun className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Moon className="h-3.5 w-3.5" aria-hidden="true" />
          )}
        </button>
        <button
          type="button"
          onClick={() => onOpenSettings(undefined)}
          aria-label="Налаштування"
          title="Налаштування"
          className={`${CHIP_BASE} ${CHIP_IDLE}`}
        >
          <Settings className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </header>
  );
};
