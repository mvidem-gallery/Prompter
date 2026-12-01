import { useEffect, useRef, useState } from "react";
import { buildWsUrl, notifyAuthError } from "../api/auth";
import type { WsEventFrame } from "../types/api";

export type WsStatus = "connecting" | "open" | "closed";

interface UseWebSocketOptions {
  onEvent: (frame: WsEventFrame) => void;
  onReconnect?: () => void;
  enabled?: boolean;
}

export function useWebSocket({ onEvent, onReconnect, enabled = true }: UseWebSocketOptions) {
  const [status, setStatus] = useState<WsStatus>("closed");
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;
  const onReconnectRef = useRef(onReconnect);
  onReconnectRef.current = onReconnect;

  useEffect(() => {
    if (!enabled) {
      setStatus("closed");
      return;
    }

    let cancelled = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let attempt = 0;
    let hasConnectedOnce = false;
    let hadDrop = false;

    const connect = () => {
      if (cancelled) return;
      const wsUrl = buildWsUrl();
      setStatus("connecting");

      try {
        socket = new WebSocket(wsUrl);
      } catch {
        hadDrop = true;
        scheduleReconnect();
        return;
      }

      socket.onopen = () => {
        if (cancelled) return;
        const shouldSync = hasConnectedOnce || hadDrop;
        hasConnectedOnce = true;
        hadDrop = false;
        attempt = 0;
        setStatus("open");
        if (shouldSync) {
          onReconnectRef.current?.();
        }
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

      socket.onclose = (event) => {
        if (cancelled) return;
        if (event.code === 4401) {
          // Token rejected: reconnecting cannot help.
          cancelled = true;
          setStatus("closed");
          notifyAuthError();
          return;
        }
        hadDrop = true;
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
