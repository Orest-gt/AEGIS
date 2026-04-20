"""
AEGIS API — WebSocket Manager
================================
Manages real-time WebSocket connections to the Director.
When an ASYNC_EXCEPTION fires, all connected Director clients
receive the exception payload immediately.

This is the "always-live" notification backbone.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("aegis.api.websocket")


class DirectorWebSocketManager:
    """
    Manages active Director WebSocket connections.

    Design:
      - Supports multiple simultaneous Director sessions (e.g., browser + mobile).
      - On exception fire, broadcasts to ALL connected clients.
      - Connection failures are isolated — one bad socket doesn't block others.
    """

    def __init__(self):
        self._active_connections: list[WebSocket] = []

    @property
    def connection_count(self) -> int:
        return len(self._active_connections)

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new Director WebSocket connection."""
        await websocket.accept()
        self._active_connections.append(websocket)
        logger.info(
            "Director WebSocket connected | total_connections=%d",
            self.connection_count,
        )

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket."""
        if websocket in self._active_connections:
            self._active_connections.remove(websocket)
        logger.info(
            "Director WebSocket disconnected | total_connections=%d",
            self.connection_count,
        )

    async def broadcast(self, data: dict[str, Any]) -> None:
        """
        Broadcast a message to ALL connected Director clients.
        Failed sends are logged but never block other connections.
        """
        stale: list[WebSocket] = []
        for connection in self._active_connections:
            try:
                await connection.send_json(data)
            except Exception as e:
                logger.warning("WebSocket send failed: %s — marking stale", e)
                stale.append(connection)

        # Clean up stale connections
        for ws in stale:
            self.disconnect(ws)

    async def broadcast_exception(self, exception_data: dict[str, Any]) -> None:
        """
        Broadcast an ASYNC_EXCEPTION payload to the Director.
        Wraps the exception in a typed envelope for client-side routing.
        """
        envelope = {
            "type": "ASYNC_EXCEPTION",
            "payload": _serialize(exception_data),
        }
        await broadcast_to_director(envelope)


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_manager = DirectorWebSocketManager()


def get_ws_manager() -> DirectorWebSocketManager:
    """Returns the singleton WebSocket manager."""
    return _manager


async def broadcast_to_director(data: dict[str, Any]) -> None:
    """Module-level shortcut for broadcasting to all Director connections."""
    await _manager.broadcast(data)


def _serialize(obj: Any) -> Any:
    """Recursively serialize UUIDs, datetimes, and enums to JSON-safe types."""
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(item) for item in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    if hasattr(obj, "value") and isinstance(obj, type(obj)):
        return str(obj.value)
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError):
        return str(obj)
