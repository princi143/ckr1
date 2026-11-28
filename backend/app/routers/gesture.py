"""Module 1 API — hand gesture recognition (REST single-frame + live WebSocket)."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.events import log_event
from app.core.imaging import bgr_to_rgb, decode_base64_image
from app.modules.gesture import GestureRecognizer, get_gesture_recognizer
from app.schemas import FrameRequest, GestureFrameResult, GestureResponse

logger = logging.getLogger("chakravyuh.gesture")
router = APIRouter(prefix="/api/gesture", tags=["gesture"])

# Signals worth logging to the event timeline (anything but "no signal")
NOTABLE_GESTURES = {"HALT / FREEZE", "ENEMY SIGHTED / POI", "NEGATIVE"}


@router.post("/frame", response_model=GestureResponse)
def analyze_frame(payload: FrameRequest, db: Session = Depends(get_db)):
    frame_bgr = decode_base64_image(payload.image_base64)
    recognizer = get_gesture_recognizer()
    results = recognizer.process(bgr_to_rgb(frame_bgr))

    for r in results:
        if r.gesture_label in NOTABLE_GESTURES:
            log_event(
                db,
                module="gesture",
                event_type=r.gesture_key.lower(),
                severity="warning" if r.gesture_label != "ENEMY SIGHTED / POI" else "critical",
                message=f"Hand signal detected: {r.gesture_label} ({r.handedness} hand)",
                source=payload.source,
            )

    return GestureResponse(
        results=[
            GestureFrameResult(
                hand_index=r.hand_index,
                handedness=r.handedness,
                gesture_key=r.gesture_key,
                gesture_label=r.gesture_label,
                confidence=r.confidence,
                landmarks=r.landmarks,
            )
            for r in results
        ]
    )


@router.websocket("/ws")
async def gesture_ws(websocket: WebSocket):
    """Live stream: client sends {"image_base64": "..."} JSON text frames,
    server replies with the same shape as /api/gesture/frame's `results`."""
    await websocket.accept()
    # A dedicated recognizer per connection avoids lock contention with other
    # live sessions and is cheap (no model re-download, just a new session).
    recognizer = GestureRecognizer()
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                frame_bgr = decode_base64_image(msg["image_base64"])
            except Exception as exc:  # noqa: BLE001
                await websocket.send_text(json.dumps({"error": str(exc)}))
                continue

            results = recognizer.process(bgr_to_rgb(frame_bgr))
            await websocket.send_text(
                json.dumps(
                    {
                        "results": [
                            {
                                "hand_index": r.hand_index,
                                "handedness": r.handedness,
                                "gesture_key": r.gesture_key,
                                "gesture_label": r.gesture_label,
                                "confidence": r.confidence,
                                "landmarks": r.landmarks,
                            }
                            for r in results
                        ]
                    }
                )
            )
    except WebSocketDisconnect:
        pass
    finally:
        recognizer.close()
