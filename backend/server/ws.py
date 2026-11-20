"""WebSocket hub bridging EventBus topics to connected browser/webview clients."""

from __future__ import annotations

import asyncio
import json
import threading
from typing import Any, Callable

from fastapi import WebSocket, WebSocketDisconnect

from backend.core.events import (
    AppEvent,
    EventBus,
    TOPIC_CHAT,
    TOPIC_LOG,
    TOPIC_RESPONSE,
    TOPIC_SESSION,
    TOPIC_STATUS,
    TOPIC_TRANSCRIPT,
)

WS_TOPICS: tuple[str, ...] = (
    TOPIC_TRANSCRIPT,
    TOPIC_RESPONSE,
    TOPIC_CHAT,
    TOPIC_SESSION,
    TOPIC_STATUS,
    TOPIC_LOG,
)


def serialize_event_frame(event: AppEvent) -> str:
    """Serialize an AppEvent into a JSON WebSocket frame."""
    return json.dumps(
        {
            "topic": event.topic,
            "seq": event.seq,
            "timestamp": event.timestamp.isoformat(),
            "payload": event.payload,
        },
        ensure_ascii=False,
    )


class WebSocketHub:
    """Thread-safe fan-out hub forwarding EventBus events to WebSocket clients."""

    def __init__(self, topics: tuple[str, ...] = WS_TOPICS) -> None:
        self._topics = topics
        self._lock = threading.Lock()
        self._clients: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._unsubscribers: list[Callable[[], None]] = []

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def attach_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        """Bind the asyncio event loop used to schedule WebSocket sends."""
        with self._lock:
            self._loop = loop

    def subscribe(self, event_bus: EventBus) -> None:
        """Subscribe to configured EventBus topics."""
        self.unsubscribe()
        for topic in self._topics:
            unsub = event_bus.subscribe(topic, self.publish_event)
            self._unsubscribers.append(unsub)

    def unsubscribe(self) -> None:
        """Remove all EventBus subscriptions."""
        for unsub in self._unsubscribers:
            try:
                unsub()
            except Exception:
                continue
        self._unsubscribers.clear()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a WebSocket client."""
        await websocket.accept()
        with self._lock:
            self._clients.add(websocket)
            if self._loop is None:
                self._loop = asyncio.get_running_loop()

    def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a WebSocket client."""
        with self._lock:
            self._clients.discard(websocket)

    def publish_event(self, event: AppEvent) -> None:
        """Thread-safe EventBus callback that schedules async broadcast."""
        with self._lock:
            loop = self._loop
            has_clients = bool(self._clients)

        if loop is None or not has_clients or loop.is_closed():
            return

        frame = serialize_event_frame(event)
        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        if running_loop is loop:
            loop.create_task(self._broadcast_text(frame))
        else:
            loop.call_soon_threadsafe(lambda: loop.create_task(self._broadcast_text(frame)))

    async def _broadcast_text(self, frame: str) -> None:
        with self._lock:
            clients = list(self._clients)

        if not clients:
            return

        stale: list[WebSocket] = []
        for client in clients:
            try:
                await client.send_text(frame)
            except Exception:
                stale.append(client)

        if stale:
            with self._lock:
                for client in stale:
                    self._clients.discard(client)

    async def handle_connection(self, websocket: WebSocket) -> None:
        """Serve a single WebSocket client until disconnect."""
        await self.connect(websocket)
        try:
            while True:
                raw = await websocket.receive_text()
                if raw.strip().lower() == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            self.disconnect(websocket)
