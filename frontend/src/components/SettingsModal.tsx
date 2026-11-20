import React, { useState } from "react";
import { Save, Settings, X } from "lucide-react";
import type { AppConfig, AudioDeviceInfo } from "../types/api";

interface SettingsModalProps {
  config: AppConfig;
  inputDevices: AudioDeviceInfo[];
  loopbackDevices: AudioDeviceInfo[];
  availableResponderModels: string[];
  availableTranscriberModels: string[];
  onSave: (patch: Partial<AppConfig>) => Promise<void>;
  onClose: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  config,
  inputDevices,
  loopbackDevices,
  availableResponderModels,
  availableTranscriberModels,
  onSave,
  onClose,
}) => {
  const [draft, setDraft] = useState<AppConfig>({ ...config });
  const [customModel, setCustomModel] = useState("");
  const [saving, setSaving] = useState(false);

  const handleAddCustomModel = () => {
    const trimmed = customModel.trim();
    if (!trimmed) return;
    setDraft((prev) => ({
      ...prev,
      active_responder_model: trimmed,
      gemini_responder_models: prev.gemini_responder_models.includes(trimmed)
        ? prev.gemini_responder_models
        : [...prev.gemini_responder_models, trimmed],
    }));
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
        gemini_transcriber_model: draft.gemini_transcriber_model,
        active_responder_model: draft.active_responder_model,
        gemini_responder_models: draft.gemini_responder_models,
        speaker_device_index: draft.speaker_device_index,
        mic_device_index: draft.mic_device_index,
        auto_respond: draft.auto_respond,
        include_transcript_context: draft.include_transcript_context,
        max_chat_history: draft.max_chat_history,
        interview_system_prompt: draft.interview_system_prompt,
        chat_system_prompt: draft.chat_system_prompt,
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const responderOptions = Array.from(
    new Set([...availableResponderModels, ...draft.gemini_responder_models])
  );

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
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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

          {/* Gemini Responder Model */}
          <div className="space-y-2 rounded-xl border border-gemini-border/60 bg-gemini-bg/50 p-3.5">
            <label className="block space-y-1">
              <span className="text-xs font-medium text-gemini-muted">
                Активна модель Gemini для відповідей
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

            <div className="flex gap-2">
              <input
                type="text"
                value={customModel}
                onChange={(e) => setCustomModel(e.target.value)}
                placeholder="Додати власну модель Gemini (напр. gemini-2.5-pro)..."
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

          {/* Audio Devices */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
          <div className="space-y-3">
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
