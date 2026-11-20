import { useEffect, useRef, useState } from "react";
import type { WsEventFrame } from "../types/api";

export type WsStatus = "connecting" | "open" | "closed";

interface UseWebSocketOptions {
  onEvent: (frame: WsEventFrame) => void;
  enabled?: boolean;
}

export function useWebSocket({ onEvent, enabled = true }: UseWebSocketOptions) {
  const [status, setStatus] = useState<WsStatus>("closed");
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!enabled) {
      setStatus("closed");
      return;
    }

    let cancelled = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let attempt = 0;

    const connect = () => {
      if (cancelled) return;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.host}/ws`;
      setStatus("connecting");

      try {
        socket = new WebSocket(wsUrl);
      } catch {
        scheduleReconnect();
        return;
      }

      socket.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setStatus("open");
      };

      socket.onmessage = (event) => {
        if (cancelled) return;
        try {
          const parsed = JSON.parse(String(event.data)) as WsEventFrame;
          if (parsed && typeof parsed.topic === "string") {
            onEventRef.current(parsed);
          }
        } catch {
          // Ignore malformed non-JSON frames
        }
      };

      socket.onerror = () => {
        socket?.close();
      };

      socket.onclose = () => {
        if (cancelled) return;
        setStatus("closed");
        scheduleReconnect();
      };
    };

    const scheduleReconnect = () => {
      if (cancelled) return;
      const delayMs = Math.min(8000, 500 * Math.pow(1.6, attempt));
      attempt += 1;
      reconnectTimer = window.setTimeout(connect, delayMs);
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
      }
      if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
        socket.close();
      }
    };
  }, [enabled]);

  return { status };
}
