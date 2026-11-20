import React, { useCallback, useRef } from "react";

interface SplitHandleProps {
  direction: "horizontal" | "vertical";
  onDragDelta: (deltaPx: number) => void;
  onDragEnd?: () => void;
  className?: string;
  title?: string;
}

export const SplitHandle: React.FC<SplitHandleProps> = ({
  direction,
  onDragDelta,
  onDragEnd,
  className = "",
  title = "Перетягніть для зміни розміру",
}) => {
  const lastPosRef = useRef<number>(0);

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      lastPosRef.current = direction === "horizontal" ? e.clientX : e.clientY;
      document.body.style.cursor = direction === "horizontal" ? "col-resize" : "row-resize";
      document.body.style.userSelect = "none";

      const handleMouseMove = (moveEvent: MouseEvent) => {
        const current = direction === "horizontal" ? moveEvent.clientX : moveEvent.clientY;
        const delta = current - lastPosRef.current;
        if (delta !== 0) {
          lastPosRef.current = current;
          onDragDelta(delta);
        }
      };

      const handleMouseUp = () => {
        document.body.style.cursor = "";
        document.body.style.userSelect = "";
        window.removeEventListener("mousemove", handleMouseMove);
        window.removeEventListener("mouseup", handleMouseUp);
        onDragEnd?.();
      };

      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
    },
    [direction, onDragDelta, onDragEnd]
  );

  const isHorizontal = direction === "horizontal";

  return (
    <div
      role="separator"
      aria-orientation={isHorizontal ? "vertical" : "horizontal"}
      title={title}
      onMouseDown={handleMouseDown}
      className={`group relative flex shrink-0 items-center justify-center transition-colors ${
        isHorizontal
          ? "w-2 cursor-col-resize hover:bg-gemini-accent/15"
          : "h-2 cursor-row-resize hover:bg-gemini-accent/15"
      } ${className}`}
    >
      <div
        className={`rounded-full bg-gemini-border/70 transition-colors group-hover:bg-gemini-accent ${
          isHorizontal ? "h-10 w-0.5" : "h-0.5 w-12"
        }`}
      />
    </div>
  );
};
