"""CHAKRAVYUH backend entrypoint.

Run locally (Windows 11 / PowerShell, from the backend/ directory):

    .venv\\Scripts\\Activate.ps1
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

The interactive API docs are then at http://localhost:8000/docs
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import ALLOWED_ORIGINS, APP_NAME, APP_VERSION, STATIC_DIR
from app.core.database import init_db
from app.routers import coverage, dashboard, detection, events, gesture, personnel, video, zones

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("chakravyuh")

app = FastAPI(title=APP_NAME, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(zones.router)
app.include_router(gesture.router)
app.include_router(detection.router)
app.include_router(coverage.router)
app.include_router(personnel.router)
app.include_router(video.router)
app.include_router(events.router)
app.include_router(dashboard.router)


@app.exception_handler(RuntimeError)
async def runtime_error_handler(request: Request, exc: RuntimeError):
    # Model-asset downloads (hand_landmarker.task, the face cascade) and the
    # first-use YOLO weights fetch all raise RuntimeError on failure (e.g. no
    # internet on first run). Surface that clearly instead of a bare 500.
    logger.error("RuntimeError on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    logger.info("%s backend started (v%s)", APP_NAME, APP_VERSION)

    # Warm up the personnel recognizer from any previously-enrolled faces on disk.
    try:
        from app.core.database import Personnel, SessionLocal
        from app.modules.personnel import retrain_from_disk

        db = SessionLocal()
        try:
            names = {p.label_id: p.name for p in db.query(Personnel).filter(Personnel.is_active == True)}  # noqa: E712
            retrain_from_disk(names)
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not warm up personnel recognizer on startup: %s", exc)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}
