"""Helper for writing an Event row and broadcasting it to the live "events"
WebSocket topic in one call — used by every module's router."""
from __future__ import annotations

import asyncio
import json
from typing import Optional

from sqlalchemy.orm import Session

from app.core.database import Event
from app.core.ws_manager import topic_manager


def log_event(
    db: Session,
    module: str,
    event_type: str,
    message: str,
    severity: str = "info",
    zone_id: Optional[int] = None,
    source: Optional[str] = None,
    snapshot_path: Optional[str] = None,
    meta: Optional[dict] = None,
) -> Event:
    event = Event(
        module=module,
        event_type=event_type,
        severity=severity,
        message=message,
        zone_id=zone_id,
        source=source,
        snapshot_path=snapshot_path,
        meta_json=json.dumps(meta) if meta else None,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    payload = {
        "id": event.id,
        "module": event.module,
        "event_type": event.event_type,
        "severity": event.severity,
        "message": event.message,
        "zone_id": event.zone_id,
        "source": event.source,
        "created_at": event.created_at.isoformat(),
    }
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(topic_manager.broadcast("events", payload))
    except RuntimeError:
        pass  # no running loop (e.g. called from a sync background thread with no loop)

    return event
