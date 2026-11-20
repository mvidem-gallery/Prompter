import React from "react";
import { RotateCcw, SlidersHorizontal, X } from "lucide-react";
import { DEFAULT_WIDGET_SCALES, type WidgetKey, type WidgetScales } from "../types/api";

interface ScalePopoverProps {
  scales: WidgetScales;
  onChangeScale: (key: WidgetKey, value: number) => void;
  onReset: () => void;
  onClose: () => void;
}

const LABELS: { key: WidgetKey; label: string }[] = [
  { key: "header", label: "Шапка" },
  { key: "toolbar", label: "Панель дій" },
  { key: "transcript", label: "Транскрипт" },
  { key: "chat", label: "Чат (відповіді)" },
  { key: "composer", label: "Поле вводу" },
  { key: "logs", label: "Журнал логів" },
];

export const ScalePopover: React.FC<ScalePopoverProps> = ({
  scales,
  onChangeScale,
  onReset,
  onClose,
}) => {
  return (
    <div className="absolute right-3 top-14 z-50 w-80 rounded-2xl border border-gemini-border bg-gemini-surface p-4 shadow-2xl">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-medium text-gemini-text">
          <SlidersHorizontal className="h-4 w-4 text-gemini-accent" />
          <span>Масштаб віджетів</span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onReset}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
            title="Скинути до 100%"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>100%</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gemini-muted transition hover:bg-gemini-hover hover:text-gemini-text"
            aria-label="Закрити"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {LABELS.map(({ key, label }) => {
          const val = scales[key] ?? DEFAULT_WIDGET_SCALES[key];
          return (
            <div key={key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="text-gemini-text">{label}</span>
                <span className="font-mono text-gemini-accent">{Math.round(val * 100)}%</span>
              </div>
              <input
                type="range"
                min={0.75}
                max={1.6}
                step={0.05}
                value={val}
                onChange={(e) => onChangeScale(key, parseFloat(e.target.value))}
                className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-gemini-elevated accent-gemini-accent"
              />
            </div>
          );
        })}
      </div>
    </div>
  );
};
