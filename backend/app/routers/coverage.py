"""Module 5 API — coverage reliability + human/background motion split."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.config import COVERAGE_ALERT_COOLDOWN_S
from app.core.database import Zone, get_db
from app.core.events import log_event
from app.core.imaging import decode_base64_image
from app.modules.coverage import get_coverage_map
from app.modules.detection import get_human_detector, zones_from_db_rows
from app.schemas import CoverageResponse, FrameRequest

router = APIRouter(prefix="/api/coverage", tags=["coverage"])

# Per (source, zone_id) / per source -> last known state, so an event is only
# logged on a genuine state *transition* (not every frame), and a cooldown
# stops the same transition from flapping into a flood of events.
_zone_last_state: dict[tuple[str, int], str] = {}
_zone_last_alert_at: dict[tuple[str, int], float] = {}
_camera_last_state: dict[str, str] = {}
_camera_last_alert_at: dict[str, float] = {}


def _maybe_log_zone_transitions(db: Session, source: str, zone_reliability: list[dict]) -> None:
    now = time.time()
    for zr in zone_reliability:
        key = (source, zr["zone_id"])
        prev = _zone_last_state.get(key)
        _zone_last_state[key] = zr["state"]
        if prev is None or prev == zr["state"]:
            continue  # first observation, or no change
        if now - _zone_last_alert_at.get(key, 0.0) < COVERAGE_ALERT_COOLDOWN_S:
            continue

        if zr["state"] in ("degraded", "unavailable"):
            _zone_last_alert_at[key] = now
            log_event(
                db,
                module="coverage",
                event_type="coverage_degraded",
                severity="critical" if zr["state"] == "unavailable" else "warning",
                message=(
                    f"Coverage under restricted zone '{zr['name']}' is now {zr['state']} "
                    f"({zr['reliability'] * 100:.0f}% of its area reliably visible) — an "
                    "intrusion there may not be reliably detected."
                ),
                zone_id=zr["zone_id"],
                source=source,
            )
        elif zr["state"] == "ok" and prev in ("degraded", "unavailable"):
            _zone_last_alert_at[key] = now
            log_event(
                db,
                module="coverage",
                event_type="coverage_restored",
                severity="info",
                message=f"Coverage under restricted zone '{zr['name']}' has recovered to reliable.",
                zone_id=zr["zone_id"],
                source=source,
            )


def _maybe_log_camera_transition(db: Session, source: str, state: str, score: float) -> None:
    now = time.time()
    prev = _camera_last_state.get(source)
    _camera_last_state[source] = state
    if prev is None or prev == state:
        return
    if now - _camera_last_alert_at.get(source, 0.0) < COVERAGE_ALERT_COOLDOWN_S:
        return

    if state == "unavailable":
        _camera_last_alert_at[source] = now
        log_event(
            db,
            module="coverage",
            event_type="camera_blind",
            severity="critical",
            message=f"Camera '{source}' has lost reliable coverage (score {score:.0f}/100) — view may be blocked.",
            source=source,
        )
    elif state == "ok" and prev in ("degraded", "unavailable"):
        _camera_last_alert_at[source] = now
        log_event(
            db,
            module="coverage",
            event_type="camera_recovered",
            severity="info",
            message=f"Camera '{source}' coverage has recovered (score {score:.0f}/100).",
            source=source,
        )


def _analyze(db: Session, image_base64: str, source: str) -> dict:
    frame_bgr = decode_base64_image(image_base64)
    zone_rows = db.query(Zone).filter(Zone.is_active == True).all()  # noqa: E712
    zones = zones_from_db_rows(zone_rows)

    # Reuses the same YOLO person detector as the intrusion module so "human"
    # here means exactly what it means there — one shared notion of "person".
    people = get_human_detector().detect(frame_bgr)

    result = get_coverage_map(source).analyse(frame_bgr, people=people, zones=zones)

    _maybe_log_zone_transitions(db, source, result["zone_reliability"])
    _maybe_log_camera_transition(db, source, result["state"], result["score"])
    return result


@router.post("/frame", response_model=CoverageResponse)
def analyze_frame(payload: FrameRequest, db: Session = Depends(get_db)):
    return _analyze(db, payload.image_base64, payload.source)


@router.websocket("/ws")
async def coverage_ws(websocket: WebSocket):
    from app.core.database import SessionLocal

    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            db = SessionLocal()
            try:
                msg = json.loads(raw)
                source = msg.get("source", "webcam-0")
                result = _analyze(db, msg["image_base64"], source)
                await websocket.send_text(json.dumps(result))
            except Exception as exc:  # noqa: BLE001
                await websocket.send_text(json.dumps({"error": str(exc)}))
            finally:
                db.close()
    except WebSocketDisconnect:
        pass
