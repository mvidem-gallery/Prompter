import React, { useMemo, useState } from "react";
import { ArrowDown, Search, User, Users, X } from "lucide-react";
import { useSmartAutoScroll } from "../hooks/useSmartAutoScroll";
import type { TranscriptEntry } from "../types/api";

interface TranscriptPaneProps {
  scale: number;
  entries: TranscriptEntry[];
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

export const TranscriptPane: React.FC<TranscriptPaneProps> = ({ scale, entries }) => {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter(
      (item) =>
        item.text.toLowerCase().includes(q) || item.speaker.toLowerCase().includes(q)
    );
  }, [entries, query]);

  const {
    containerRef,
    bottomRef,
    showJumpToLatest,
    handleScroll,
    scrollToBottom,
  } = useSmartAutoScroll([filtered.length], filtered.length > 0);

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
    </section>
  );
};
