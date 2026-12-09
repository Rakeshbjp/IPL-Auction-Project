"""
WebSocket Live Auction Stream backed by Redis Pub/Sub.
Ensures every connected browser receives instant bid, hammer, mode, and RTM
events seamlessly even across multiple Gunicorn + Uvicorn worker processes.
"""

import asyncio
import contextlib
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.redis import AUCTION_EVENTS_CHANNEL, redis_manager

router = APIRouter(tags=["WebSocket Streaming"])


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)

    async def broadcast_text(self, message: str) -> None:
        stale = []
        for ws in list(self.active_connections):
            try:
                await ws.send_text(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.active_connections.discard(ws)


ws_manager = ConnectionManager()


async def redis_pubsub_listener() -> None:
    """Background coroutine forwarding Redis Pub/Sub events to local WebSocket clients."""
    while True:
        try:
            r = await redis_manager.connect()
            pubsub = r.pubsub()
            await pubsub.subscribe(AUCTION_EVENTS_CHANNEL)
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    await ws_manager.broadcast_text(str(message["data"]))
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(1.0)


@router.websocket("/ws/v1/auction")
async def auction_websocket(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive; handle client ping messages
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"event":"PONG"}')
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
