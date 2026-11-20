import { useCallback, useEffect, useRef, useState } from "react";
import type React from "react";

const NEAR_BOTTOM_THRESHOLD_PX = 64;

/**
 * Smart auto-scroll lock for streaming feeds:
 * - Auto-scrolls to bottom when the user is already near the bottom.
 * - Pauses auto-scroll when the user scrolls up to read earlier entries.
 * - Exposes `showJumpToLatest` and `scrollToBottom` for a floating "Jump to latest" button.
 */
export function useSmartAutoScroll(deps: React.DependencyList, hasContent: boolean) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const isAtBottomRef = useRef(true);
  const [isAtBottom, setIsAtBottom] = useState(true);

  const handleScroll = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distanceFromBottom <= NEAR_BOTTOM_THRESHOLD_PX;
    isAtBottomRef.current = nearBottom;
    setIsAtBottom((prev) => (prev === nearBottom ? prev : nearBottom));
  }, []);

  useEffect(() => {
    if (!isAtBottomRef.current) return;
    const el = containerRef.current;
    if (el) {
      el.scrollTop = el.scrollHeight;
    } else {
      bottomRef.current?.scrollIntoView({ behavior: "auto" });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  const scrollToBottom = useCallback(() => {
    const el = containerRef.current;
    isAtBottomRef.current = true;
    setIsAtBottom(true);
    if (el) {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    } else {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, []);

  return {
    containerRef,
    bottomRef,
    isAtBottom,
    showJumpToLatest: hasContent && !isAtBottom,
    handleScroll,
    scrollToBottom,
  };
}
