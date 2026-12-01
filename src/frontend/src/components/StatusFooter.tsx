import React from "react";
import { Download, ScrollText, SlidersHorizontal, Trash2, Wifi, WifiOff } from "lucide-react";
import type { WsStatus } from "../hooks/useWebSocket";
import type { LogEntry, StatusInfo } from "../types/api";
import { Popover } from "./Popover";

export const CLEAR_SESSION_CONFIRM =
  "Очистити сесію? Транскрипт, чат і файли контексту буде видалено.";

/** Components shown in the footer, in order: [statuses key, label]. */
export const FOOTER_STATUSES: [string, string][] = [
  ["audio", "Audio"],
  ["whisper", "Whisper"],
  ["gemini", "AI"],
];

interface StatusFooterProps {
  statuses: Record<string, StatusInfo>;
  wsStatus: WsStatus;
  logs: LogEntry[];
  showLogs: boolean;
  onToggleLogs: () => void;
  onExport: (format: "md" | "json") => void;
  onClearSession: () => void;
  showScalePopover: boolean;
  onToggleScalePopover: () => void;
  /** The ScalePopover element, rendered above the Aa button when open. */
  scalePopover?: React.ReactNode;
}

function dotClass(kind?: string): string {
  switch (kind) {
    case "ok":
      return "bg-gemini-success";
    case "warn":
      return "bg-gemini-warn";
    case "error":
      return "bg-gemini-danger";
    case "info":
      return "bg-gemini-accent";
    default:
      return "bg-gemini-muted";
  }
}

export function countErrorLogs(logs: LogEntry[]): number {
  return logs.filter((l) => /^(error|critical|fatal)/i.test(l.level)).length;
}

const BTN =
  "inline-flex items-center gap-1 rounded-lg px-2 py-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text focus:outline-none focus-visible:ring-2 focus-visible:ring-gemini-accent";

export const StatusFooter: React.FC<StatusFooterProps> = ({
  statuses,
  wsStatus,
  logs,
  showLogs,
  onToggleLogs,
  onExport,
  onClearSession,
  showScalePopover,
  onToggleScalePopover,
  scalePopover,
}) => {
  const errorCount = countErrorLogs(logs);
  return (
    <footer
      aria-label="Статус"
      className="relative z-30 flex shrink-0 flex-wrap items-center justify-between gap-2 border-t border-gemini-border/70 bg-gemini-surface px-3 py-1 text-[12px]"
    >
      <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-gemini-muted">
        {FOOTER_STATUSES.map(([key, label]) => {
          const st = statuses[key];
          return (
            <li key={key} className="flex items-center gap-1.5" data-status={key}>
              <span>{label}</span>
              <span
                className={`h-2 w-2 rounded-full ${dotClass(st?.kind)}`}
                aria-label={`${label}: ${st?.kind ?? "unknown"}`}
              />
              <span className="max-w-[180px] truncate" title={st?.text}>
                {st?.text || "—"}
              </span>
            </li>
          );
        })}
        <li
          className="flex items-center gap-1.5"
          title={`WebSocket: ${wsStatus}`}
          data-status="ws"
        >
          {wsStatus === "open" ? (
            <Wifi className="h-3.5 w-3.5 text-gemini-success" aria-hidden="true" />
          ) : (
            <WifiOff
              className={`h-3.5 w-3.5 ${
                wsStatus === "connecting" ? "animate-pulse text-gemini-warn" : "text-gemini-danger"
              }`}
              aria-hidden="true"
            />
          )}
          <span>WS: {wsStatus}</span>
        </li>
      </ul>

      <div className="flex items-center gap-1">
        <Popover
          ariaLabel="Експорт сесії"
          title="Експортувати сесію"
          placement="top"
          align="right"
          triggerClassName={BTN}
          panelClassName="w-40 !p-1.5"
          trigger={
            <>
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              <span>export ▾</span>
            </>
          }
        >
          {(close) => (
            <div className="flex flex-col">
              {(["md", "json"] as const).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => {
                    close();
                    onExport(fmt);
                  }}
                  className="rounded-lg px-2.5 py-1.5 text-left text-[13px] hover:bg-gemini-hover"
                >
                  {fmt === "md" ? "Markdown (.md)" : "JSON (.json)"}
                </button>
              ))}
            </div>
          )}
        </Popover>

        <button
          type="button"
          onClick={() => {
            if (window.confirm(CLEAR_SESSION_CONFIRM)) onClearSession();
          }}
          className={`${BTN} hover:!text-gemini-danger`}
          title="Очистити сесію"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Очистити сесію</span>
        </button>

        <button
          type="button"
          onClick={onToggleLogs}
          aria-pressed={showLogs}
          className={`${BTN} ${showLogs ? "!bg-gemini-accent/15 !text-gemini-accent" : ""}`}
          title="Показати або сховати журнал логів"
        >
          <ScrollText className="h-3.5 w-3.5" aria-hidden="true" />
          <span>logs {showLogs ? "▾" : "▴"}</span>
          {errorCount > 0 && (
            <span
              className="rounded-full bg-gemini-danger px-1.5 text-[11px] font-semibold text-gemini-bg"
              aria-label={`Помилок: ${errorCount}`}
              data-testid="log-error-count"
            >
              {errorCount}
            </span>
          )}
        </button>

        <div className="relative">
          <button
            type="button"
            onClick={onToggleScalePopover}
            aria-expanded={showScalePopover}
            className={`${BTN} ${showScalePopover ? "!bg-gemini-accent/15 !text-gemini-accent" : ""}`}
            title="Масштаб віджетів"
            aria-label="Масштаб віджетів"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Aa</span>
          </button>
          {showScalePopover && scalePopover}
        </div>
      </div>
    </footer>
  );
};
