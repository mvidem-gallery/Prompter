import React, { useCallback, useEffect, useId, useRef, useState } from "react";

interface PopoverProps {
  /** Content of the trigger button. */
  trigger: React.ReactNode;
  ariaLabel: string;
  title?: string;
  /** Extra classes for the trigger button. */
  triggerClassName?: string;
  /** Extra classes for the panel (width etc.). */
  panelClassName?: string;
  placement?: "bottom" | "top";
  align?: "left" | "right";
  children: React.ReactNode | ((close: () => void) => React.ReactNode);
}

/**
 * Accessible popover: the trigger is a real button with aria-expanded/aria-controls,
 * a click outside or Esc closes the panel, and Esc returns focus to the trigger.
 */
export const Popover: React.FC<PopoverProps> = ({
  trigger,
  ariaLabel,
  title,
  triggerClassName = "",
  panelClassName = "",
  placement = "bottom",
  align = "left",
  children,
}) => {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const panelId = useId();

  const close = useCallback((returnFocus = true) => {
    setOpen(false);
    if (returnFocus) buttonRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!open) return;
    const onMouseDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        // Keep the global Esc handler (cancel generation) from also firing.
        e.stopPropagation();
        e.preventDefault();
        close(true);
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open, close]);

  const pos = `${placement === "top" ? "bottom-full mb-2" : "top-full mt-2"} ${
    align === "right" ? "right-0" : "left-0"
  }`;

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        aria-label={ariaLabel}
        title={title ?? ariaLabel}
        onClick={() => setOpen((v) => !v)}
        className={triggerClassName}
      >
        {trigger}
      </button>
      {open && (
        <div
          id={panelId}
          role="dialog"
          aria-label={ariaLabel}
          className={`absolute z-50 rounded-2xl border border-gemini-border bg-gemini-surface p-3 text-gemini-text shadow-2xl ${pos} ${panelClassName}`}
        >
          {typeof children === "function" ? children(() => close(true)) : children}
        </div>
      )}
    </div>
  );
};

export const CHIP_BASE =
  "inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[0.85em] font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-gemini-accent";
export const CHIP_IDLE =
  "border-gemini-border bg-gemini-elevated text-gemini-text hover:border-gemini-accent/60 hover:bg-gemini-hover";
