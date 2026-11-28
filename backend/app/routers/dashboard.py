"""Aggregate counts for the dashboard header tiles."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import Event, Personnel, Zone, get_db
from app.schemas import DashboardSummary, EventOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db)):
    today_start = dt.datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    total_today = db.query(Event).filter(Event.created_at >= today_start).count()
    active_zones = db.query(Zone).filter(Zone.is_active == True).count()  # noqa: E712
    enrolled = db.query(Personnel).filter(Personnel.is_active == True).count()  # noqa: E712
    recent_critical = (
        db.query(Event).filter(Event.severity == "critical").order_by(Event.id.desc()).limit(5).all()
    )

    return DashboardSummary(
        total_events_today=total_today,
        active_zones=active_zones,
        enrolled_personnel=enrolled,
        recent_critical_events=[EventOut.model_validate(e) for e in recent_critical],
        modules_status={
            "gesture": "online",
            "intrusion": "online",
            "coverage": "online",
            "video": "online",
            "personnel": "online",
        },
    )
