"""A minimal per-topic WebSocket connection manager.

Topics used in this project: "events" (global alert feed for the dashboard
header/toast stream). Live camera streams (gesture / detection / personnel)
are each a dedicated single-connection WebSocket handled directly in their
router, since each is a 1:1 "one browser tab streaming one camera" session
rather than a broadcast topic.
"""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict

from fastapi import WebSocket


class TopicManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, topic: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._connections[topic].add(ws)

    async def disconnect(self, topic: str, ws: WebSocket) -> None:
        async with self._lock:
            self._connections[topic].discard(ws)

    async def broadcast(self, topic: str, payload: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._connections.get(topic, [])):
            try:
                await ws.send_text(json.dumps(payload))
            except Exception:  # noqa: BLE001
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections[topic].discard(ws)


topic_manager = TopicManager()
