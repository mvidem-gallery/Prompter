import React, { useState } from "react";
import { ArrowUp, Code2, FileText, Lightbulb, Sigma, Square } from "lucide-react";

interface ChatComposerProps {
  scale: number;
  generating: boolean;
  includeTranscriptContext: boolean;
  onToggleTranscriptContext: (next: boolean) => void;
  onSend: (text: string) => void;
  onCancel: () => void;
  inputRef?: React.RefObject<HTMLTextAreaElement>;
}

const QUICK_CHIPS = [
  {
    label: "Поясни",
    icon: Lightbulb,
    prompt: "Поясни це простою мовою та наведи ключові тези:",
  },
  {
    label: "Формула",
    icon: Sigma,
    prompt: "Наведи точні математичні формули у форматі LaTeX та поясни змінні:",
  },
  {
    label: "Код",
    icon: Code2,
    prompt: "Напиши чистий приклад коду та поясни складність:",
  },
  {
    label: "Підсумуй",
    icon: FileText,
    prompt: "Зроби стислий підсумок останньої частини співбесіди:",
  },
];

export const ChatComposer: React.FC<ChatComposerProps> = ({
  scale,
  generating,
  includeTranscriptContext,
  onToggleTranscriptContext,
  onSend,
  onCancel,
  inputRef,
}) => {
  const [text, setText] = useState("");

  const submit = () => {
    const trimmed = text.trim();
    if (!trimmed || generating) return;
    onSend(trimmed);
    setText("");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  const applyChip = (promptPrefix: string) => {
    setText((prev) => (prev.trim() ? `${promptPrefix}\n${prev}` : `${promptPrefix} `));
  };

  return (
    <div
      style={{ fontSize: `${13.5 * scale}px` }}
      className="flex h-full flex-col justify-between rounded-2xl border border-gemini-border/80 bg-gemini-surface px-3.5 py-2.5 shadow-lg"
    >
      {/* Top row: Quick chips + transcript context toggle */}
      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {QUICK_CHIPS.map(({ label, icon: Icon, prompt }) => (
            <button
              key={label}
              type="button"
              onClick={() => applyChip(prompt)}
              className="inline-flex items-center gap-1 rounded-full border border-gemini-border/70 bg-gemini-elevated/80 px-2.5 py-0.5 text-[0.78em] text-gemini-text transition hover:border-gemini-accent/60 hover:bg-gemini-hover"
            >
              <Icon className="h-3 w-3 text-gemini-accent" />
              <span>{label}</span>
            </button>
          ))}
        </div>

        <label className="inline-flex cursor-pointer select-none items-center gap-1.5 text-[0.78em] text-gemini-muted hover:text-gemini-text">
          <input
            type="checkbox"
            checked={includeTranscriptContext}
            onChange={(e) => onToggleTranscriptContext(e.target.checked)}
            className="h-3.5 w-3.5 rounded border-gemini-border bg-gemini-bg accent-gemini-accent"
          />
          <span>Контекст транскрипту</span>
        </label>
      </div>

      {/* Input + Send/Stop */}
      <div className="flex min-h-0 flex-1 items-end gap-2">
        <textarea
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Запитайте Gemini... (Enter — надіслати, Shift+Enter — новий рядок, Ctrl+K — фокус)"
          className="h-full max-h-full min-h-[38px] w-full resize-none bg-transparent py-1 text-[0.95em] text-gemini-text placeholder-gemini-muted outline-none"
        />

        {generating ? (
          <button
            type="button"
            onClick={onCancel}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gemini-danger/20 text-gemini-danger transition hover:bg-gemini-danger/30"
            title="Зупинити генерацію"
          >
            <Square className="h-4 w-4 fill-current" />
          </button>
        ) : (
          <button
            type="button"
            onClick={submit}
            disabled={!text.trim()}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gemini-accent text-gemini-bg transition hover:bg-gemini-accentHover disabled:cursor-not-allowed disabled:bg-gemini-elevated disabled:text-gemini-muted"
            title="Надіслати"
          >
            <ArrowUp className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  );
};
