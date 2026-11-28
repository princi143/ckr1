"""Restricted-zone CRUD, shared by the detection and video-analysis modules."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import Zone, get_db
from app.schemas import ZoneCreate, ZoneOut

router = APIRouter(prefix="/api/zones", tags=["zones"])


def _to_out(zone: Zone) -> ZoneOut:
    return ZoneOut(
        id=zone.id,
        name=zone.name,
        points=[tuple(p) for p in json.loads(zone.points_json)],
        camera_source=zone.camera_source,
        is_active=zone.is_active,
        created_at=zone.created_at,
    )


@router.get("", response_model=list[ZoneOut])
def list_zones(db: Session = Depends(get_db)):
    zones = db.query(Zone).order_by(Zone.id).all()
    return [_to_out(z) for z in zones]


@router.post("", response_model=ZoneOut)
def create_zone(payload: ZoneCreate, db: Session = Depends(get_db)):
    zone = Zone(
        name=payload.name,
        points_json=json.dumps(payload.points),
        camera_source=payload.camera_source,
        is_active=True,
    )
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return _to_out(zone)


@router.put("/{zone_id}", response_model=ZoneOut)
def update_zone(zone_id: int, payload: ZoneCreate, db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone:
        raise HTTPException(404, "Zone not found")
    zone.name = payload.name
    zone.points_json = json.dumps(payload.points)
    zone.camera_source = payload.camera_source
    db.commit()
    db.refresh(zone)
    return _to_out(zone)


@router.delete("/{zone_id}")
def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone:
        raise HTTPException(404, "Zone not found")
    db.delete(zone)
    db.commit()
    return {"ok": True}


@router.patch("/{zone_id}/toggle", response_model=ZoneOut)
def toggle_zone(zone_id: int, db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone:
        raise HTTPException(404, "Zone not found")
    zone.is_active = not zone.is_active
    db.commit()
    db.refresh(zone)
    return _to_out(zone)
