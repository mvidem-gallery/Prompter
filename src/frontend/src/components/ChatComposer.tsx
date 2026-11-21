import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Code2,
  FileText,
  Lightbulb,
  Paperclip,
  Sigma,
  Square,
  X,
} from "lucide-react";
import type { ContextFileMeta } from "../types/api";

interface ChatComposerProps {
  scale: number;
  generating: boolean;
  includeTranscriptContext: boolean;
  onToggleTranscriptContext: (next: boolean) => void;
  onSend: (text: string) => void;
  onCancel: () => void;
  inputRef?: React.RefObject<HTMLTextAreaElement>;
  pendingInsert?: { id: number; text: string } | null;
  contextFiles?: ContextFileMeta[];
  uploadingFiles?: boolean;
  onUploadFiles?: (files: File[]) => void;
  onToggleContextFile?: (id: string, enabled: boolean) => void;
  onRemoveContextFile?: (id: string) => void;
  onClearContextFiles?: () => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatFileTypeBadge(name: string, mimeType: string): string {
  const dotIdx = name.lastIndexOf(".");
  if (dotIdx > 0 && dotIdx < name.length - 1) {
    return name.slice(dotIdx + 1).toUpperCase().slice(0, 6);
  }
  if (mimeType.includes("/")) {
    return mimeType.split("/")[1].toUpperCase().slice(0, 6);
  }
  return "FILE";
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
  pendingInsert,
  contextFiles = [],
  uploadingFiles = false,
  onUploadFiles,
  onToggleContextFile,
  onRemoveContextFile,
  onClearContextFiles,
}) => {
  const [text, setText] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const dragDepthRef = useRef(0);

  useEffect(() => {
    if (!pendingInsert?.text) return;
    const addition = pendingInsert.text.trim();
    if (!addition) return;
    setText((prev) => {
      const trimmedPrev = prev.trimEnd();
      return trimmedPrev ? `${trimmedPrev}\n${addition}` : addition;
    });
    requestAnimationFrame(() => {
      inputRef?.current?.focus();
    });
  }, [pendingInsert, inputRef]);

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

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = Array.from(e.target.files ?? []);
    if (selected.length > 0 && onUploadFiles) {
      onUploadFiles(selected);
    }
    e.target.value = "";
  };

  const handleDragEnter = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.dataTransfer?.types?.includes("Files")) {
      dragDepthRef.current += 1;
      setIsDragging(true);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) {
      setIsDragging(false);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current = 0;
    setIsDragging(false);
    const dropped = Array.from(e.dataTransfer?.files ?? []);
    if (dropped.length > 0 && onUploadFiles) {
      onUploadFiles(dropped);
    }
  };

  return (
    <div
      style={{ fontSize: `${13.5 * scale}px` }}
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={`relative flex h-full flex-col justify-between rounded-2xl border px-3.5 py-2 shadow-lg transition ${
        isDragging
          ? "border-gemini-accent bg-gemini-accent/10 ring-2 ring-gemini-accent/40"
          : "border-gemini-border/80 bg-gemini-surface"
      }`}
    >
      <input
        ref={fileInputRef}
        type="file"
        multiple
        onChange={handleFileInputChange}
        className="hidden"
        aria-label="Attach context files"
      />

      {/* Top row: Quick chips + transcript context toggle */}
      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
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

      {/* Attached context file chips */}
      {contextFiles.length > 0 && (
        <div className="mb-1 flex max-h-14 flex-wrap items-center gap-1.5 overflow-y-auto py-0.5">
          {contextFiles.map((file) => {
            const typeBadge = formatFileTypeBadge(file.name, file.mime_type);
            const sizeBadge = formatFileSize(file.size_bytes);
            return (
              <div
                key={file.id}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[0.75em] transition ${
                  file.enabled
                    ? "border-gemini-accent/50 bg-gemini-elevated text-gemini-text"
                    : "border-gemini-border/50 bg-gemini-bg/50 text-gemini-muted opacity-65"
                }`}
              >
                <button
                  type="button"
                  onClick={() => onToggleContextFile?.(file.id, !file.enabled)}
                  title={
                    file.enabled
                      ? "Включено в контекст (натисніть, щоб вимкнути)"
                      : "Вимкнено з контексту (натисніть, щоб увімкнути)"
                  }
                  className="inline-flex items-center gap-1.5 text-left"
                >
                  <span
                    className={`max-w-[140px] truncate ${file.enabled ? "" : "line-through"}`}
                  >
                    {file.name}
                  </span>
                  <span className="rounded bg-gemini-bg/80 px-1 py-0 text-[0.85em] text-gemini-muted">
                    {typeBadge} · {sizeBadge}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveContextFile?.(file.id)}
                  title={`Видалити ${file.name}`}
                  aria-label={`Remove ${file.name}`}
                  className="ml-0.5 rounded-full p-0.5 text-gemini-muted transition hover:bg-gemini-danger/20 hover:text-gemini-danger"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            );
          })}

          {contextFiles.length > 1 && (
            <button
              type="button"
              onClick={() => onClearContextFiles?.()}
              className="rounded-full border border-gemini-border/60 px-2 py-0.5 text-[0.72em] text-gemini-muted transition hover:border-gemini-danger/50 hover:text-gemini-danger"
              title="Очистити всі прикріплені файли"
            >
              Clear all
            </button>
          )}
        </div>
      )}

      {/* Input + Attach + Send/Stop */}
      <div className="flex min-h-0 flex-1 items-end gap-2">
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploadingFiles}
          title="Прикріпити файли контексту (текст, код, PDF, зображення)"
          aria-label="Attach files"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-gemini-border/70 bg-gemini-elevated/80 text-gemini-muted transition hover:border-gemini-accent/60 hover:text-gemini-text disabled:cursor-wait disabled:opacity-50"
        >
          <Paperclip className="h-4 w-4" />
        </button>

        <textarea
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            isDragging
              ? "Відпустіть файли, щоб додати до контексту..."
              : "Запитайте Gemini... (Enter — надіслати, Shift+Enter — новий рядок, Ctrl+K — фокус)"
          }
          className="h-full max-h-full min-h-[32px] w-full resize-none bg-transparent py-1 text-[0.95em] text-gemini-text placeholder-gemini-muted outline-none"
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
