import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  BookOpen,
  Check,
  Copy,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  X,
} from "lucide-react";
import type { AppConfig, PromptProfile } from "../types/api";

const FALLBACK_BUILTIN_PROFILES: PromptProfile[] = [
  {
    id: "technical-interview",
    name: "Технічна співбесіда",
    description:
      "Чіткі, структуровані відповіді для технічних інтерв'ю, системного дизайну та live-coding.",
    interview_system_prompt:
      "Ти асистент на технічній співбесіді. Давай чіткі, структуровані та практичні відповіді українською або мовою запитання.",
    chat_system_prompt:
      "Ти технічний AI-асистент для підготовки та проходження співбесід. Відповідай лаконічно, точно, з прикладами коду та формулами за потреби.",
    is_builtin: true,
  },
  {
    id: "student-learning",
    name: "Студент / Навчання",
    description:
      "Пояснення складних тем крок за кроком, підготовка до занять, конспекти та розв'язання задач.",
    interview_system_prompt:
      "Ти навчальний AI-тьютор. Коротко пояснюй ключові поняття, формули та кроки розв'язання, прозвучані під час лекції чи семінару.",
    chat_system_prompt:
      "Ти терплячий та зрозумілий викладач-асистент. Пояснюй матеріал крок за кроком, наводь приклади, формули LaTeX та перевіряй розуміння.",
    is_builtin: true,
  },
];

function findBuiltinDefault(
  profile: PromptProfile,
  initialProfiles: PromptProfile[]
): PromptProfile | undefined {
  const byId = FALLBACK_BUILTIN_PROFILES.find((p) => p.id === profile.id);
  if (byId) return byId;
  const byName = FALLBACK_BUILTIN_PROFILES.find((p) => p.name === profile.name);
  if (byName) return byName;
  return initialProfiles.find((p) => p.id === profile.id);
}

interface PromptProfilesModalProps {
  config: AppConfig;
  initialMode?: "manage" | "create";
  initialDraftPrompts?: {
    interview_system_prompt?: string;
    chat_system_prompt?: string;
  };
  onSave: (patch: Partial<AppConfig>) => Promise<void>;
  onClose: () => void;
}

export const PromptProfilesModal: React.FC<PromptProfilesModalProps> = ({
  config,
  initialMode = "manage",
  initialDraftPrompts,
  onSave,
  onClose,
}) => {
  const initialProfiles = useMemo<PromptProfile[]>(() => {
    const existing = config.prompt_profiles;
    if (Array.isArray(existing) && existing.length > 0) {
      return existing.map((p) => ({ ...p }));
    }
    return FALLBACK_BUILTIN_PROFILES.map((p, idx) =>
      idx === 0
        ? {
            ...p,
            interview_system_prompt:
              config.interview_system_prompt || p.interview_system_prompt,
            chat_system_prompt: config.chat_system_prompt || p.chat_system_prompt,
          }
        : { ...p }
    );
  }, [config]);

  const [createDraftId] = useState<string | null>(() =>
    initialMode === "create" ? `custom-${Date.now()}` : null
  );

  const [profiles, setProfiles] = useState<PromptProfile[]>(() => {
    if (initialMode === "create" && createDraftId) {
      return [
        ...initialProfiles,
        {
          id: createDraftId,
          name: "",
          description: "",
          interview_system_prompt:
            initialDraftPrompts?.interview_system_prompt ?? "",
          chat_system_prompt: initialDraftPrompts?.chat_system_prompt ?? "",
          is_builtin: false,
        },
      ];
    }
    return initialProfiles;
  });
  const [activeProfileId, setActiveProfileId] = useState<string>(
    config.active_prompt_profile_id || initialProfiles[0]?.id || "technical-interview"
  );
  const [selectedId, setSelectedId] = useState<string>(
    initialMode === "create" && createDraftId
      ? createDraftId
      : config.active_prompt_profile_id || initialProfiles[0]?.id || "technical-interview"
  );
  const [saving, setSaving] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const nameInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (initialMode === "create") {
      nameInputRef.current?.focus();
    }
  }, [initialMode]);

  const selectedProfile =
    profiles.find((p) => p.id === selectedId) ?? profiles[0] ?? null;

  const updateSelectedField = (
    field: "name" | "description" | "interview_system_prompt" | "chat_system_prompt",
    value: string
  ) => {
    if (!selectedProfile) return;
    if (field === "name" && value.trim()) {
      setValidationError(null);
    }
    setProfiles((prev) =>
      prev.map((p) => (p.id === selectedProfile.id ? { ...p, [field]: value } : p))
    );
  };

  const handleCreateNew = () => {
    const newId = `custom-${Date.now()}`;
    const nextProfile: PromptProfile = {
      id: newId,
      name: "Новий профіль",
      description: "",
      interview_system_prompt: "",
      chat_system_prompt: "",
      is_builtin: false,
    };
    setProfiles((prev) => [...prev, nextProfile]);
    setSelectedId(newId);
  };

  const handleCloneSelected = () => {
    if (!selectedProfile) return;
    const newId = `custom-${Date.now()}`;
    const cloned: PromptProfile = {
      ...selectedProfile,
      id: newId,
      name: `${selectedProfile.name} (копія)`,
      is_builtin: false,
    };
    setProfiles((prev) => [...prev, cloned]);
    setSelectedId(newId);
  };

  const handleResetBuiltin = () => {
    if (!selectedProfile || !selectedProfile.is_builtin) return;
    const fallback = findBuiltinDefault(selectedProfile, initialProfiles);
    if (!fallback) return;
    setProfiles((prev) =>
      prev.map((p) =>
        p.id === selectedProfile.id
          ? {
              ...p,
              name: fallback.name,
              description: fallback.description,
              interview_system_prompt: fallback.interview_system_prompt,
              chat_system_prompt: fallback.chat_system_prompt,
            }
          : p
      )
    );
  };

  const handleDeleteCustom = () => {
    if (!selectedProfile || selectedProfile.is_builtin) return;
    const remaining = profiles.filter((p) => p.id !== selectedProfile.id);
    if (remaining.length === 0) return;
    setProfiles(remaining);
    const nextSelected = remaining[0].id;
    setSelectedId(nextSelected);
    if (activeProfileId === selectedProfile.id) {
      setActiveProfileId(nextSelected);
    }
  };

  const persistProfiles = async (targetActiveId: string, closeAfter: boolean) => {
    const unnamedProfile = profiles.find((p) => !p.name.trim());
    if (unnamedProfile) {
      setSelectedId(unnamedProfile.id);
      setValidationError("Введіть назву профілю перед збереженням");
      requestAnimationFrame(() => {
        nameInputRef.current?.focus();
      });
      return;
    }
    setValidationError(null);
    const normalizedProfiles = profiles.map((p) => ({
      ...p,
      name: p.name.trim(),
    }));
    setSaving(true);
    try {
      const activeProf =
        normalizedProfiles.find((p) => p.id === targetActiveId) ?? normalizedProfiles[0];
      const patch: Partial<AppConfig> = {
        prompt_profiles: normalizedProfiles,
        active_prompt_profile_id: activeProf?.id ?? targetActiveId,
      };
      if (activeProf) {
        patch.interview_system_prompt = activeProf.interview_system_prompt;
        patch.chat_system_prompt = activeProf.chat_system_prompt;
      }
      await onSave(patch);
      setActiveProfileId(patch.active_prompt_profile_id ?? targetActiveId);
      if (closeAfter) {
        onClose();
      }
    } finally {
      setSaving(false);
    }
  };

  const handleSaveOnly = async () => {
    await persistProfiles(activeProfileId, true);
  };

  const handleActivateAndSave = async () => {
    if (!selectedProfile) return;
    await persistProfiles(selectedProfile.id, true);
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm">
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-gemini-border bg-gemini-surface shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-gemini-border/70 px-5 py-3.5">
          <div className="flex items-center gap-2 text-base font-semibold text-gemini-text">
            <BookOpen className="h-4 w-4 text-gemini-accent" />
            <span>Профілі промптів AI</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Закрити профілі промптів"
            className="rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex min-h-0 flex-1 flex-col sm:flex-row">
          {/* Left sidebar: Profile list */}
          <div className="flex w-full shrink-0 flex-col border-b border-gemini-border/70 bg-gemini-bg/40 p-3 sm:w-64 sm:border-b-0 sm:border-r">
            <div className="mb-2.5 flex items-center gap-1.5">
              <button
                type="button"
                onClick={handleCreateNew}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-gemini-accent px-3 py-2 text-xs font-medium text-gemini-bg transition hover:bg-gemini-accentHover"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>+ Новий профіль</span>
              </button>
              <button
                type="button"
                onClick={handleCloneSelected}
                disabled={!selectedProfile}
                title="Клонувати обраний профіль"
                className="inline-flex items-center justify-center rounded-xl border border-gemini-border bg-gemini-elevated p-2 text-gemini-text transition hover:bg-gemini-hover disabled:opacity-50"
              >
                <Copy className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="flex-1 space-y-1.5 overflow-y-auto pr-0.5">
              {profiles.map((profile) => {
                const isSelected = selectedProfile?.id === profile.id;
                const isActive = activeProfileId === profile.id;
                return (
                  <button
                    key={profile.id}
                    type="button"
                    onClick={() => setSelectedId(profile.id)}
                    className={`flex w-full flex-col gap-1 rounded-xl border px-3 py-2 text-left transition ${
                      isSelected
                        ? "border-gemini-accent bg-gemini-accent/15 text-gemini-text"
                        : "border-gemini-border/50 bg-gemini-surface/60 text-gemini-text hover:bg-gemini-hover"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1.5">
                      <span className="truncate text-xs font-medium">
                        {profile.name || "Без назви"}
                      </span>
                      {isActive && (
                        <span className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                          <Check className="h-2.5 w-2.5" />
                          Активний
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between text-[10px] text-gemini-muted">
                      <span>{profile.is_builtin ? "Шаблон" : "Власний"}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right pane: Profile editor */}
          {selectedProfile ? (
            <div className="flex-1 space-y-4 overflow-y-auto p-5 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded-full border border-gemini-border bg-gemini-bg px-2.5 py-0.5 text-xs text-gemini-muted">
                    {selectedProfile.is_builtin ? "Вбудований шаблон" : "Власний профіль"}
                  </span>
                  {activeProfileId === selectedProfile.id && (
                    <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                      Використовується зараз
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  {selectedProfile.is_builtin ? (
                    <button
                      type="button"
                      onClick={handleResetBuiltin}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-3 py-1.5 text-xs text-gemini-text transition hover:bg-gemini-hover"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      <span>Скинути до стандартних</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={handleDeleteCustom}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300 transition hover:bg-rose-500/20"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      <span>Видалити</span>
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">
                    Назва профілю
                  </span>
                  <input
                    ref={nameInputRef}
                    type="text"
                    value={selectedProfile.name}
                    onChange={(e) => updateSelectedField("name", e.target.value)}
                    placeholder="Наприклад: Технічна співбесіда"
                    aria-invalid={Boolean(validationError && !selectedProfile.name.trim())}
                    className={`w-full rounded-xl border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent ${
                      validationError && !selectedProfile.name.trim()
                        ? "border-rose-500"
                        : "border-gemini-border"
                    }`}
                  />
                  {validationError && !selectedProfile.name.trim() && (
                    <p className="text-xs text-rose-400">{validationError}</p>
                  )}
                </label>

                <label className="space-y-1">
                  <span className="text-xs font-medium text-gemini-muted">Опис</span>
                  <input
                    type="text"
                    value={selectedProfile.description}
                    onChange={(e) => updateSelectedField("description", e.target.value)}
                    placeholder="Короткий опис сценарію..."
                    className="w-full rounded-xl border border-gemini-border bg-gemini-bg px-3 py-2 text-gemini-text outline-none focus:border-gemini-accent"
                  />
                </label>
              </div>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-gemini-muted">
                  Інструкції Live-асистента (interview_system_prompt)
                </span>
                <textarea
                  rows={4}
                  value={selectedProfile.interview_system_prompt}
                  onChange={(e) =>
                    updateSelectedField("interview_system_prompt", e.target.value)
                  }
                  placeholder="Системний промпт для live-підказок..."
                  className="w-full rounded-xl border border-gemini-border bg-gemini-bg p-2.5 text-xs text-gemini-text outline-none focus:border-gemini-accent"
                />
              </label>

              <label className="block space-y-1">
                <span className="text-xs font-medium text-gemini-muted">
                  Інструкції AI-чату (chat_system_prompt)
                </span>
                <textarea
                  rows={5}
                  value={selectedProfile.chat_system_prompt}
                  onChange={(e) =>
                    updateSelectedField("chat_system_prompt", e.target.value)
                  }
                  placeholder="Системний промпт для AI-чату..."
                  className="w-full rounded-xl border border-gemini-border bg-gemini-bg p-2.5 text-xs text-gemini-text outline-none focus:border-gemini-accent"
                />
              </label>
            </div>
          ) : (
            <div className="flex flex-1 items-center justify-center p-6 text-sm text-gemini-muted">
              Оберіть або створіть профіль промптів
            </div>
          )}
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
            type="button"
            disabled={saving}
            onClick={() => void handleSaveOnly()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-gemini-border bg-gemini-elevated px-4 py-2 text-sm text-gemini-text transition hover:bg-gemini-hover disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? "Збереження..." : "Зберегти"}</span>
          </button>
          {selectedProfile && (
            <button
              type="button"
              disabled={saving}
              onClick={() => void handleActivateAndSave()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gemini-accent px-4 py-2 text-sm font-medium text-gemini-bg transition hover:bg-gemini-accentHover disabled:opacity-60"
            >
              <Check className="h-4 w-4" />
              <span>
                {activeProfileId === selectedProfile.id
                  ? "Зберегти та активувати"
                  : "Активувати"}
              </span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
