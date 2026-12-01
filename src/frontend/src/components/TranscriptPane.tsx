import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowDown, Check, Copy, MousePointerClick, PanelLeftClose, PanelLeftOpen, Search, Send, Trash2, User, Users, X } from "lucide-react";
import { useSmartAutoScroll } from "../hooks/useSmartAutoScroll";
import type { TranscriptEntry } from "../types/api";

interface TranscriptPaneProps {
  scale: number;
  entries: TranscriptEntry[];
  liveMode: boolean;
  onSendToChat: (text: string) => void;
  onInsertToChat: (text: string) => void;
  onClearTranscript: () => void;
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
}

interface SelectionPopover {
  text: string;
  x: number;
  y: number;
}

function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

function formatTime(iso: string): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return "";
  }
}

export const TranscriptPane: React.FC<TranscriptPaneProps> = ({
  scale,
  entries,
  liveMode,
  onSendToChat,
  onInsertToChat,
  onClearTranscript,
  collapsed = false,
  onToggleCollapsed,
}) => {
  const [query, setQuery] = useState("");
  const [sentOffset, setSentOffset] = useState(0);
  const [copied, setCopied] = useState(false);
  const [selectionPopover, setSelectionPopover] = useState<SelectionPopover | null>(null);

  useEffect(() => {
    if (entries.length < sentOffset) {
      setSentOffset(0);
    }
  }, [entries.length, sentOffset]);

  const pendingEntries = useMemo(
    () => entries.slice(Math.min(sentOffset, entries.length)),
    [entries, sentOffset]
  );

  const pendingBufferText = useMemo(
    () =>
      pendingEntries
        .map((e) => e.text.trim())
        .filter(Boolean)
        .join(" "),
    [pendingEntries]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter(
      (item) =>
        item.text.toLowerCase().includes(q) || item.speaker.toLowerCase().includes(q)
    );
  }, [entries, query]);

  const continuousChunks = useMemo(
    () =>
      filtered
        .map((entry) => entry.text.trim())
        .filter(Boolean),
    [filtered]
  );

  const continuousText = useMemo(
    () => continuousChunks.join(" "),
    [continuousChunks]
  );

  const {
    containerRef,
    bottomRef,
    showJumpToLatest,
    handleScroll,
    scrollToBottom,
  } = useSmartAutoScroll([filtered.length], filtered.length > 0);

  const updateSelectionPopover = useCallback(
    (clientX?: number, clientY?: number) => {
      const sel = window.getSelection();
      const container = containerRef.current;
      if (!sel || sel.isCollapsed || !container) {
        setSelectionPopover(null);
        return;
      }

      const selectedText = sel.toString().trim();
      if (!selectedText) {
        setSelectionPopover(null);
        return;
      }

      const anchorIn = sel.anchorNode ? container.contains(sel.anchorNode) : false;
      const focusIn = sel.focusNode ? container.contains(sel.focusNode) : false;
      if (!anchorIn && !focusIn) {
        setSelectionPopover(null);
        return;
      }

      const rect = sel.rangeCount > 0 ? sel.getRangeAt(0).getBoundingClientRect() : null;
      const rawX = clientX ?? (rect ? rect.left + rect.width / 2 - 80 : 24);
      const rawY = clientY !== undefined ? clientY - 44 : rect ? rect.top - 42 : 24;

      const maxX = Math.max(12, window.innerWidth - 260);
      const maxY = Math.max(12, window.innerHeight - 48);

      setSelectionPopover({
        text: selectedText,
        x: clamp(rawX, 12, maxX),
        y: clamp(rawY, 12, maxY),
      });
    },
    [containerRef]
  );

  useEffect(() => {
    const onSelectionChange = () => {
      const sel = window.getSelection();
      const container = containerRef.current;
      if (!sel || sel.isCollapsed || !sel.toString().trim() || !container) {
        setSelectionPopover(null);
        return;
      }
      const anchorIn = sel.anchorNode ? container.contains(sel.anchorNode) : false;
      const focusIn = sel.focusNode ? container.contains(sel.focusNode) : false;
      if (!anchorIn && !focusIn) {
        setSelectionPopover(null);
      }
    };

    document.addEventListener("selectionchange", onSelectionChange);
    return () => document.removeEventListener("selectionchange", onSelectionChange);
  }, [containerRef]);

  const handleSendBuffer = () => {
    if (!pendingBufferText) return;
    onSendToChat(pendingBufferText);
    setSentOffset(entries.length);
  };

  const handleClearBuffer = () => {
    setSentOffset(entries.length);
  };

  const clearSelectionPopover = () => {
    window.getSelection()?.removeAllRanges();
    setSelectionPopover(null);
  };

  const handleSelectIntoComposer = () => {
    if (!selectionPopover) return;
    onInsertToChat(selectionPopover.text);
    clearSelectionPopover();
  };

  const handleSendSelection = () => {
    if (!selectionPopover) return;
    onSendToChat(selectionPopover.text);
    clearSelectionPopover();
  };

  const handleCopyTranscript = async () => {
    if (!continuousText) return;
    try {
      await navigator.clipboard.writeText(continuousText);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard failures
    }
  };

  const handleClearTranscript = () => {
    onClearTranscript();
    setSentOffset(0);
    clearSelectionPopover();
  };

  if (collapsed) {
    return (
      <section className="flex h-full w-9 flex-col items-center rounded-2xl border border-gemini-border/70 bg-gemini-surface py-2">
        <button
          type="button"
          onClick={onToggleCollapsed}
          aria-label="Показати транскрипт"
          title="Показати транскрипт"
          className="rounded-lg p-1.5 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
        >
          <PanelLeftOpen className="h-4 w-4" />
        </button>
      </section>
    );
  }

  return (
    <section
      style={{ fontSize: `${13.5 * scale}px` }}
      className="flex h-full min-w-0 flex-col rounded-2xl border border-gemini-border/70 bg-gemini-surface"
    >
      <div className="flex items-center justify-between gap-2 border-b border-gemini-border/60 px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <span className="text-[0.95em] font-semibold text-gemini-text">
            Транскрипт розмови
          </span>
          <span className="rounded-full bg-gemini-elevated px-2 py-0.5 text-[0.75em] text-gemini-muted">
            {query.trim() ? `${filtered.length}/${entries.length}` : entries.length}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          {onToggleCollapsed && (
            <button
              type="button"
              onClick={onToggleCollapsed}
              aria-label="Згорнути транскрипт"
              title="Згорнути панель транскрипту"
              className="inline-flex items-center rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1 text-gemini-muted transition hover:text-gemini-text"
            >
              <PanelLeftClose className="h-3.5 w-3.5" />
            </button>
          )}
          <button
            type="button"
            onClick={handleCopyTranscript}
            disabled={!continuousText}
            className="inline-flex items-center gap-1 rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1 text-[0.78em] text-gemini-muted transition hover:text-gemini-text disabled:cursor-not-allowed disabled:opacity-40"
            title="Копіювати транскрипт"
            aria-label="Копіювати транскрипт"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-gemini-success" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={handleClearTranscript}
            disabled={entries.length === 0}
            className="inline-flex items-center gap-1 rounded-lg border border-gemini-border bg-gemini-elevated px-2 py-1 text-[0.78em] text-gemini-muted transition hover:text-gemini-danger disabled:cursor-not-allowed disabled:opacity-40"
            title="Очистити весь транскрипт"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Очистити</span>
          </button>
        </div>
      </div>

      {/* Search bar */}
      <div className="border-b border-gemini-border/50 px-3 py-2">
        <div className="flex items-center gap-2 rounded-xl border border-gemini-border/70 bg-gemini-bg/70 px-2.5 py-1.5">
          <Search className="h-3.5 w-3.5 shrink-0 text-gemini-muted" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Пошук у транскрипті..."
            className="w-full bg-transparent text-[0.88em] text-gemini-text placeholder-gemini-muted outline-none"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              className="text-gemini-muted hover:text-gemini-text"
              aria-label="Очистити пошук"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Entries */}
      <div className="relative min-h-0 flex-1">
        <div
          ref={containerRef}
          onScroll={handleScroll}
          onMouseUp={(e) => updateSelectionPopover(e.clientX, e.clientY)}
          onKeyUp={() => updateSelectionPopover()}
          className="h-full space-y-2.5 overflow-y-auto p-3"
        >
          {filtered.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center text-gemini-muted">
              <p className="text-[0.92em]">
                {entries.length === 0
                  ? "Транскрипт поки порожній. Натисніть «Почати запис» для розпізнавання мовлення."
                  : "Нічого не знайдено за вашим запитом."}
              </p>
            </div>
          ) : !liveMode ? (
            <div className="rounded-xl border border-gemini-border/40 bg-gemini-bg/60 p-3">
              <p className="select-text whitespace-pre-wrap text-[0.94em] leading-relaxed text-gemini-text">
                {continuousChunks.map((chunk, idx) => (
                  <span key={idx}>
                    {idx > 0 ? " " : ""}
                    {chunk}
                  </span>
                ))}
              </p>
            </div>
          ) : (
            filtered.map((entry, idx) => {
              const isSelf =
                entry.speaker.toLowerCase() === "you" ||
                entry.speaker.toLowerCase() === "я" ||
                entry.speaker.toLowerCase() === "candidate";
              return (
                <div
                  key={`${entry.timestamp}-${idx}`}
                  className="rounded-xl border border-gemini-border/40 bg-gemini-bg/60 p-2.5"
                >
                  <div className="mb-1 flex items-center justify-between text-[0.76em]">
                    <span
                      className={`inline-flex items-center gap-1 font-medium ${
                        isSelf ? "text-gemini-success" : "text-gemini-accent"
                      }`}
                    >
                      {isSelf ? (
                        <User className="h-3 w-3" />
                      ) : (
                        <Users className="h-3 w-3" />
                      )}
                      {entry.speaker || "Співрозмовник"}
                    </span>
                    <span className="font-mono text-gemini-muted">
                      {formatTime(entry.timestamp)}
                    </span>
                  </div>
                  <p className="whitespace-pre-wrap text-[0.92em] leading-relaxed text-gemini-text">
                    {entry.text}
                  </p>
                </div>
              );
            })
          )}
          <div ref={bottomRef} />
        </div>

        {showJumpToLatest && (
          <button
            type="button"
            onClick={scrollToBottom}
            className="absolute bottom-3 right-3 inline-flex items-center gap-1.5 rounded-full border border-gemini-border bg-gemini-elevated/95 px-3 py-1.5 text-[0.78em] font-medium text-gemini-text shadow-lg backdrop-blur transition hover:border-gemini-accent/60 hover:bg-gemini-hover"
            title="Прокрутити до останнього"
          >
            <ArrowDown className="h-3.5 w-3.5 text-gemini-accent" />
            <span>До останнього</span>
          </button>
        )}
      </div>

      {/* Renewed transcript message buffer + Send */}
      <div className="shrink-0 border-t border-gemini-border/60 bg-gemini-bg/50 p-2.5">
        <div className="mb-1.5 flex items-center justify-between gap-2">
          <span className="text-[0.78em] font-medium text-gemini-muted">
            Нове повідомлення ({pendingEntries.length})
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={handleClearBuffer}
              disabled={!pendingBufferText}
              className="inline-flex items-center gap-1 rounded-lg border border-gemini-border bg-gemini-surface px-2 py-1 text-[0.78em] text-gemini-muted transition hover:text-gemini-text disabled:cursor-not-allowed disabled:opacity-40"
              title="Очистити накопичений буфер транскрипту"
            >
              <Trash2 className="h-3 w-3" />
              <span>Очистити</span>
            </button>
            <button
              type="button"
              onClick={handleSendBuffer}
              disabled={!pendingBufferText}
              className="inline-flex items-center gap-1 rounded-lg bg-gemini-accent px-2.5 py-1 text-[0.78em] font-medium text-gemini-bg transition hover:bg-gemini-accentHover disabled:cursor-not-allowed disabled:opacity-40"
              title="Надіслати накопичений транскрипт у чат"
            >
              <Send className="h-3 w-3" />
              <span>Надіслати</span>
            </button>
          </div>
        </div>
        <div className="max-h-24 min-h-[2.25rem] overflow-y-auto rounded-xl border border-gemini-border/60 bg-gemini-bg/80 px-2.5 py-1.5 text-[0.85em] leading-snug text-gemini-text">
          {pendingBufferText || (
            <span className="text-gemini-muted">
              Нові репліки автоматично збираються сюди для надсилання...
            </span>
          )}
        </div>
      </div>

      {selectionPopover && (
        <div
          role="menu"
          onMouseDown={(e) => e.preventDefault()}
          style={{ left: `${selectionPopover.x}px`, top: `${selectionPopover.y}px` }}
          className="fixed z-50 inline-flex items-center gap-1 rounded-xl border border-gemini-accent/60 bg-gemini-elevated p-1 text-[0.82em] font-medium text-gemini-text shadow-xl backdrop-blur"
        >
          <button
            type="button"
            role="menuitem"
            onClick={handleSelectIntoComposer}
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 transition hover:bg-gemini-hover hover:text-gemini-accent"
          >
            <MousePointerClick className="h-3.5 w-3.5" />
            <span>Select</span>
          </button>
          <div className="h-4 w-px bg-gemini-border/70" />
          <button
            type="button"
            role="menuitem"
            onClick={handleSendSelection}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gemini-accent/15 px-2.5 py-1 text-gemini-accent transition hover:bg-gemini-accent hover:text-gemini-bg"
          >
            <Send className="h-3.5 w-3.5" />
            <span>Send selected</span>
          </button>
        </div>
      )}
    </section>
  );
};
