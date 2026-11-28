"""Unified event timeline — read history + subscribe to the live feed."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import Event, get_db
from app.core.ws_manager import topic_manager
from app.schemas import EventOut

router = APIRouter(tags=["events"])


@router.get("/api/events", response_model=list[EventOut])
def list_events(
    module: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(Event)
    if module:
        q = q.filter(Event.module == module)
    if severity:
        q = q.filter(Event.severity == severity)
    return q.order_by(Event.id.desc()).limit(limit).all()


@router.websocket("/ws/events")
async def events_ws(websocket: WebSocket):
    await topic_manager.connect("events", websocket)
    try:
        while True:
            # This topic is server -> client only; we still need to await
            # something so the connection stays open and we notice disconnects.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await topic_manager.disconnect("events", websocket)
