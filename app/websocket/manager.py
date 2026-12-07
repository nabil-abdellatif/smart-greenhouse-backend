"""WebSocket connection manager with safe, thread-aware broadcasting.

Envelope (exact): {"type": <event type>, "timestamp": <ISO-8601 UTC>, "data": {...}}
Event types: sensor_update, device_update, prediction_update, alert, system_status.
"""
import asyncio
import logging

from fastapi import WebSocket

from app.core.constants import EVENT_TYPES
from app.core.time import to_iso, utcnow

logger = logging.getLogger(__name__)


def build_envelope(event_type: str, data: dict) -> dict:
    if event_type not in EVENT_TYPES:
        raise ValueError(f"Unsupported event type: {event_type}")
    return {"type": event_type, "timestamp": to_iso(utcnow()), "data": data}


class ConnectionManager:
    def __init__(self, send_timeout: float = 2.0):
        self._connections: set[WebSocket] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tasks: set[asyncio.Task] = set()
        self.send_timeout = send_timeout

    # lifecycle -------------------------------------------------------
    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def count(self) -> int:
        return len(self._connections)

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)
        logger.info("WebSocket client connected (%d total)", self.count)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._connections:
            self._connections.discard(ws)
            logger.info("WebSocket client disconnected (%d total)", self.count)

    async def close_all(self) -> None:
        for ws in list(self._connections):
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass
            self.disconnect(ws)

    # sending ---------------------------------------------------------
    async def send_event(self, ws: WebSocket, event_type: str, data: dict) -> None:
        await asyncio.wait_for(ws.send_json(build_envelope(event_type, data)), self.send_timeout)

    async def _safe_send(self, ws: WebSocket, message: dict) -> None:
        try:
            await asyncio.wait_for(ws.send_json(message), self.send_timeout)
        except Exception as exc:  # noqa: BLE001 - a dead/slow client must never break the others
            logger.info("Dropping WebSocket client (%s)", type(exc).__name__)
            self.disconnect(ws)

    async def broadcast(self, event_type: str, data: dict) -> None:
        if not self._connections:
            return
        message = build_envelope(event_type, data)
        await asyncio.gather(*(self._safe_send(ws, message) for ws in list(self._connections)))

    def _schedule(self, coro) -> None:
        loop = self._loop
        if loop is None or loop.is_closed() or not loop.is_running():
            coro.close()
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            task = loop.create_task(coro)
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        else:
            asyncio.run_coroutine_threadsafe(coro, loop)

    async def _broadcast_many(self, events: list[tuple[str, dict]]) -> None:
        for event_type, data in events:  # sequential => per-client ordering is preserved
            await self.broadcast(event_type, data)

    def publish(self, event_type: str, data: dict) -> None:
        """Thread-safe fire-and-forget broadcast; callable from sync routes and the tick thread."""
        self._schedule(self.broadcast(event_type, data))

    def publish_many(self, events: list[tuple[str, dict]]) -> None:
        if events:
            self._schedule(self._broadcast_many(list(events)))
