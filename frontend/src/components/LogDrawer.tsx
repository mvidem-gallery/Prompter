import React, { useMemo, useState } from "react";
import { ScrollText, Trash2, X } from "lucide-react";
import type { LogEntry } from "../types/api";

interface LogDrawerProps {
  scale: number;
  logs: LogEntry[];
  onClear: () => void;
  onClose: () => void;
}

const LEVELS = ["ALL", "INFO", "WARNING", "ERROR"] as const;

export const LogDrawer: React.FC<LogDrawerProps> = ({
  scale,
  logs,
  onClear,
  onClose,
}) => {
  const [levelFilter, setLevelFilter] = useState<(typeof LEVELS)[number]>("ALL");

  const filtered = useMemo(() => {
    if (levelFilter === "ALL") return logs;
    return logs.filter((entry) => entry.level.toUpperCase() === levelFilter);
  }, [logs, levelFilter]);

  return (
    <section
      style={{ fontSize: `${12.5 * scale}px` }}
      className="flex h-full flex-col rounded-2xl border border-gemini-border/70 bg-gemini-surface"
    >
      <div className="flex items-center justify-between border-b border-gemini-border/60 px-3.5 py-2">
        <div className="flex items-center gap-2">
          <ScrollText className="h-3.5 w-3.5 text-gemini-accent" />
          <span className="font-semibold text-gemini-text">Журнал подій</span>
          <span className="rounded-full bg-gemini-elevated px-2 py-0.5 text-[0.8em] text-gemini-muted">
            {filtered.length}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <div className="flex items-center rounded-lg border border-gemini-border/70 bg-gemini-bg p-0.5">
            {LEVELS.map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setLevelFilter(lvl)}
                className={`rounded-md px-2 py-0.5 text-[0.78em] transition ${
                  levelFilter === lvl
                    ? "bg-gemini-elevated font-medium text-gemini-accent"
                    : "text-gemini-muted hover:text-gemini-text"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={onClear}
            className="rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
            title="Очистити логи"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
            title="Сховати логи"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2.5 font-mono text-[0.86em] leading-relaxed">
        {filtered.length === 0 ? (
          <div className="flex h-full items-center justify-center text-gemini-muted">
            Немає записів журналу.
          </div>
        ) : (
          filtered.map((entry, idx) => {
            const lvl = entry.level.toUpperCase();
            const colorClass =
              lvl === "ERROR"
                ? "text-gemini-danger"
                : lvl === "WARNING"
                ? "text-gemini-warn"
                : "text-gemini-text";
            return (
              <div key={`${entry.seq}-${idx}`} className={`whitespace-pre-wrap ${colorClass}`}>
                {entry.formatted || `[${entry.level}] ${entry.source}: ${entry.message}`}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
};
