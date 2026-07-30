"""
Per-event WebSocket connection registry and broadcaster.

Single-process, in-memory registry — sufficient at this app's target scale
(one campus event at a time per admin). A future multi-instance deployment
would swap this for a shared broker (e.g. Redis Pub/Sub) behind the same
`broadcast` interface; nothing calling this module would need to change.
"""
import asyncio
import uuid
from dataclasses import dataclass, field

from fastapi import WebSocket


@dataclass
class _Connection:
    websocket: WebSocket
    role: str  # "admin" | "team"


@dataclass
class ConnectionManager:
    _connections: dict[str, list[_Connection]] = field(default_factory=dict)
    _loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self) -> None:
        """Call once from an app startup hook so sync request handlers can
        schedule a broadcast onto the running loop via `broadcast_threadsafe`,
        even before any client has connected."""
        self._loop = asyncio.get_running_loop()

    async def connect(self, event_id: uuid.UUID, websocket: WebSocket, role: str) -> None:
        if self._loop is None:
            self._loop = asyncio.get_running_loop()
        await websocket.accept()
        key = str(event_id)
        self._connections.setdefault(key, []).append(_Connection(websocket, role))

    def disconnect(self, event_id: uuid.UUID, websocket: WebSocket) -> None:
        key = str(event_id)
        conns = self._connections.get(key)
        if not conns:
            return
        self._connections[key] = [c for c in conns if c.websocket is not websocket]
        if not self._connections[key]:
            del self._connections[key]

    def connected_count(self, event_id: uuid.UUID, role: str | None = None) -> int:
        conns = self._connections.get(str(event_id), [])
        if role is None:
            return len(conns)
        return sum(1 for c in conns if c.role == role)

    async def broadcast(self, event_id: uuid.UUID, message: dict, role: str | None = None) -> None:
        key = str(event_id)
        conns = self._connections.get(key, [])
        dead: list[_Connection] = []
        for conn in conns:
            if role is not None and conn.role != role:
                continue
            try:
                await conn.websocket.send_json(message)
            except Exception:
                dead.append(conn)
        if dead:
            self._connections[key] = [c for c in conns if c not in dead]

    def broadcast_threadsafe(self, event_id: uuid.UUID, message: dict, role: str | None = None) -> None:
        """Schedules `broadcast` from a sync context (a normal `def` FastAPI
        route runs in a worker thread, not the event loop)."""
        if self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(self.broadcast(event_id, message, role), self._loop)


manager = ConnectionManager()
