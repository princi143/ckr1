"""Module 4 API — authorized personnel registry + live/REST identification."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.config import FACE_UPLOADS_DIR
from app.core.database import Personnel, get_db
from app.core.events import log_event
from app.core.imaging import decode_base64_image
from app.modules.personnel import get_personnel_verifier, retrain_from_disk
from app.schemas import FaceBoxResult, FrameRequest, PersonnelIdentifyResponse, PersonnelOut

router = APIRouter(prefix="/api/personnel", tags=["personnel"])

_UNVERIFIED_COOLDOWN_S = 10.0
_last_unverified_at = 0.0


def _next_label_id(db: Session) -> int:
    max_label = db.query(Personnel.label_id).order_by(Personnel.label_id.desc()).first()
    return (max_label[0] + 1) if max_label else 1


def _retrain_and_refresh(db: Session) -> None:
    names = {p.label_id: p.name for p in db.query(Personnel).filter(Personnel.is_active == True)}  # noqa: E712
    retrain_from_disk(names)


@router.get("", response_model=list[PersonnelOut])
def list_personnel(db: Session = Depends(get_db)):
    return db.query(Personnel).order_by(Personnel.id).all()


@router.post("/enroll", response_model=PersonnelOut)
async def enroll_personnel(
    name: str = Form(...),
    role: str = Form(""),
    badge_id: str = Form(""),
    photos: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    if not photos:
        raise HTTPException(400, "At least one enrollment photo is required.")

    label_id = _next_label_id(db)
    person = Personnel(name=name, role=role or None, badge_id=badge_id or None, label_id=label_id, photo_count=0)
    db.add(person)
    db.commit()
    db.refresh(person)

    label_dir: Path = FACE_UPLOADS_DIR / str(label_id)
    label_dir.mkdir(parents=True, exist_ok=True)

    saved = 0
    for i, photo in enumerate(photos):
        suffix = Path(photo.filename or "photo.jpg").suffix or ".jpg"
        dest = label_dir / f"{i}{suffix}"
        with dest.open("wb") as f:
            shutil.copyfileobj(photo.file, f)
        saved += 1

    person.photo_count = saved
    db.commit()
    db.refresh(person)

    _retrain_and_refresh(db)
    log_event(
        db, module="personnel", event_type="enrolled", severity="info",
        message=f"Enrolled '{name}' into the personnel registry ({saved} photo(s)).",
    )
    return person


@router.delete("/{personnel_id}")
def delete_personnel(personnel_id: int, db: Session = Depends(get_db)):
    person = db.get(Personnel, personnel_id)
    if not person:
        raise HTTPException(404, "Personnel not found")
    label_dir = FACE_UPLOADS_DIR / str(person.label_id)
    if label_dir.exists():
        shutil.rmtree(label_dir, ignore_errors=True)
    name = person.name
    db.delete(person)
    db.commit()
    _retrain_and_refresh(db)
    log_event(db, module="personnel", event_type="removed", severity="info", message=f"Removed '{name}' from registry.")
    return {"ok": True}


@router.post("/retrain")
def manual_retrain(db: Session = Depends(get_db)):
    _retrain_and_refresh(db)
    return {"ok": True}


def _identify_and_maybe_log(db: Session, frame, source: str) -> list[FaceBoxResult]:
    global _last_unverified_at
    verifier = get_personnel_verifier()
    faces = verifier.identify(frame)

    name_by_label = {p.label_id: p.name for p in db.query(Personnel)}
    out = []
    now = time.time()
    for f in faces:
        name = name_by_label.get(f.label_id) if f.label_id is not None else None
        out.append(
            FaceBoxResult(
                box_xywh=f.box_xywh, label_id=f.label_id, name=name,
                confidence=f.confidence, is_authorized=f.is_authorized,
            )
        )
        if not f.is_authorized and now - _last_unverified_at >= _UNVERIFIED_COOLDOWN_S:
            _last_unverified_at = now
            log_event(
                db, module="personnel", event_type="unverified_person", severity="warning",
                message="Unverified face detected — not in personnel registry.", source=source,
            )
    return out


@router.post("/identify", response_model=PersonnelIdentifyResponse)
def identify_frame(payload: FrameRequest, db: Session = Depends(get_db)):
    frame = decode_base64_image(payload.image_base64)
    faces = _identify_and_maybe_log(db, frame, payload.source)
    return PersonnelIdentifyResponse(faces=faces)


@router.websocket("/ws")
async def personnel_ws(websocket: WebSocket):
    from app.core.database import SessionLocal

    await websocket.accept()
    try:
        while True:
            raw = await websocket.receive_text()
            db = SessionLocal()
            try:
                msg = json.loads(raw)
                frame = decode_base64_image(msg["image_base64"])
                source = msg.get("source", "webcam-0")
                faces = _identify_and_maybe_log(db, frame, source)
                await websocket.send_text(json.dumps({"faces": [f.model_dump() for f in faces]}))
            except Exception as exc:  # noqa: BLE001
                await websocket.send_text(json.dumps({"error": str(exc)}))
            finally:
                db.close()
    except WebSocketDisconnect:
        pass
