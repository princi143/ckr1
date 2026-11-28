"""Module 2 API — human detection + restricted-zone intrusion alerts."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import Zone, get_db
from app.core.events import log_event
from app.core.imaging import decode_base64_image
from app.modules.detection import get_human_detector, zones_from_db_rows
from app.schemas import DetectionResponse, FrameRequest, PersonBoxResult

router = APIRouter(prefix="/api/detection", tags=["detection"])

# Avoid flooding the event log: only log a renewed intrusion for the same
# zone after this many seconds of no detection in it.
_INTRUSION_COOLDOWN_S = 5.0
_last_intrusion_at: dict[int, float] = {}


def _maybe_log_intrusions(db: Session, people, source: str) -> None:
    now = time.time()
    for det in people:
        for zone_id in det.zone_ids_violated:
            last = _last_intrusion_at.get(zone_id, 0.0)
            if now - last >= _INTRUSION_COOLDOWN_S:
                _last_intrusion_at[zone_id] = now
                zone = db.get(Zone, zone_id)
                zone_name = zone.name if zone else f"#{zone_id}"
                log_event(
                    db,
                    module="intrusion",
                    event_type="zone_intrusion",
                    severity="critical",
                    message=f"Person detected in restricted zone '{zone_name}' (confidence {det.confidence:.2f})",
                    zone_id=zone_id,
                    source=source,
                )


@router.post("/frame", response_model=DetectionResponse)
def analyze_frame(payload: FrameRequest, db: Session = Depends(get_db)):
    frame_bgr = decode_base64_image(payload.image_base64)
    zone_rows = db.query(Zone).filter(Zone.is_active == True).all()  # noqa: E712
    zones = zones_from_db_rows(zone_rows)

    detector = get_human_detector()
    people = detector.detect(frame_bgr, zones=zones)
    _maybe_log_intrusions(db, people, payload.source)

    return DetectionResponse(
        people=[
            PersonBoxResult(
                box_xyxy=p.box_xyxy,
                confidence=p.confidence,
                foot_point=p.foot_point,
                zone_ids_violated=p.zone_ids_violated,
            )
            for p in people
        ],
        zones_checked=[z.id for z in zones],
    )


@router.websocket("/ws")
async def detection_ws(websocket: WebSocket):
    from app.core.database import SessionLocal

    await websocket.accept()
    detector = get_human_detector()
    try:
        while True:
            raw = await websocket.receive_text()
            db = SessionLocal()
            try:
                msg = json.loads(raw)
                frame_bgr = decode_base64_image(msg["image_base64"])
                source = msg.get("source", "webcam-0")

                zone_rows = db.query(Zone).filter(Zone.is_active == True).all()  # noqa: E712
                zones = zones_from_db_rows(zone_rows)
                people = detector.detect(frame_bgr, zones=zones)
                _maybe_log_intrusions(db, people, source)

                await websocket.send_text(
                    json.dumps(
                        {
                            "people": [
                                {
                                    "box_xyxy": p.box_xyxy,
                                    "confidence": p.confidence,
                                    "foot_point": p.foot_point,
                                    "zone_ids_violated": p.zone_ids_violated,
                                }
                                for p in people
                            ],
                            "zones_checked": [z.id for z in zones],
                        }
                    )
                )
            except Exception as exc:  # noqa: BLE001
                await websocket.send_text(json.dumps({"error": str(exc)}))
            finally:
                db.close()
    except WebSocketDisconnect:
        pass
