"""
WebSocket connection manager — Phase 5.

Holds all active dashboard WebSocket connections and broadcasts messages to
every connected client simultaneously. Imported as a singleton (manager)
by api/main.py and route handlers that need to push real-time events.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import WebSocket

log = logging.getLogger("[VAULTSIM] [WEBSOCKET]")


class ConnectionManager:
    """Manages the pool of active WebSocket connections."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        log.info("WS client connected — total: %d", len(self.active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        log.info("WS client disconnected — total: %d", len(self.active_connections))

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Send JSON-serialised message to all connected clients; prune dead connections."""
        payload = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        for ws in list(self.active_connections):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)


# Module-level singleton — imported everywhere that needs to broadcast.
manager = ConnectionManager()
