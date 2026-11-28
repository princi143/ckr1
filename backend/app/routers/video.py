"""Module 3 API — CCTV video upload + background analysis + results."""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import APP_DIR, PROCESSED_DIR, VIDEO_UPLOADS_DIR
from app.core.database import SessionLocal, VideoJob, Zone, get_db
from app.core.events import log_event
from app.modules.detection import zones_from_db_rows
from app.modules.video_analysis import analyze_video
from app.schemas import VideoJobOut

router = APIRouter(prefix="/api/video", tags=["video"])

ALLOWED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def _run_job(job_id: int, input_path: Path, output_path: Path, run_face_id: bool) -> None:
    db = SessionLocal()
    try:
        job = db.get(VideoJob, job_id)
        if not job:
            return
        job.status = "processing"
        db.commit()

        zone_rows = db.query(Zone).filter(Zone.is_active == True).all()  # noqa: E712
        zones = zones_from_db_rows(zone_rows)

        def on_progress(done: int, total: int) -> None:
            # Lightweight progress ping — separate short-lived session to avoid
            # holding the main transaction open across the whole video.
            p_db = SessionLocal()
            try:
                p_job = p_db.get(VideoJob, job_id)
                if p_job:
                    p_job.processed_frames = done
                    p_job.total_frames = total
                    p_job.progress = round(done / total, 3) if total else 0.0
                    p_db.commit()
            finally:
                p_db.close()

        summary = analyze_video(
            input_path, output_path, zones=zones, run_face_id=run_face_id, on_progress=on_progress
        )

        job.status = "done"
        job.progress = 1.0
        job.fps = summary["fps"]
        job.total_frames = summary["total_frames"]
        job.processed_frames = summary["total_frames"]
        job.duration_seconds = summary["duration_seconds"]
        job.summary_json = json.dumps(summary)
        job.processed_video_path = str(output_path.relative_to(APP_DIR))
        from datetime import datetime as _dt

        job.completed_at = _dt.utcnow()
        db.commit()

        severity = "critical" if summary["total_intrusion_events"] or summary["total_unverified_events"] else "info"
        log_event(
            db, module="video", event_type="analysis_complete", severity=severity,
            message=(
                f"Analysis of '{job.original_filename}' complete: "
                f"{summary['total_intrusion_events']} intrusion event(s), "
                f"{summary['total_unverified_events']} unverified-person event(s)."
            ),
            source=job.original_filename,
        )
    except Exception as exc:  # noqa: BLE001
        job = db.get(VideoJob, job_id)
        if job:
            job.status = "error"
            job.error_message = str(exc)
            db.commit()
    finally:
        db.close()


@router.post("/upload", response_model=VideoJobOut)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    run_face_id: bool = Form(False),
    db: Session = Depends(get_db),
):
    suffix = Path(file.filename or "upload.mp4").suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(400, f"Unsupported video format '{suffix}'. Allowed: {sorted(ALLOWED_VIDEO_SUFFIXES)}")

    stored_name = f"{uuid.uuid4().hex}{suffix}"
    input_path = VIDEO_UPLOADS_DIR / stored_name
    with input_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    job = VideoJob(
        original_filename=file.filename or stored_name,
        stored_filename=stored_name,
        status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    output_path = PROCESSED_DIR / f"analyzed_{stored_name}"
    if not output_path.suffix == ".mp4":
        output_path = output_path.with_suffix(".mp4")

    background_tasks.add_task(_run_job, job.id, input_path, output_path, run_face_id)
    return job


@router.get("/jobs", response_model=list[VideoJobOut])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(VideoJob).order_by(VideoJob.id.desc()).all()


@router.get("/jobs/{job_id}", response_model=VideoJobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(VideoJob, job_id)
    if not job:
        raise HTTPException(404, "Video job not found")
    return job


@router.get("/jobs/{job_id}/download")
def download_processed(job_id: int, db: Session = Depends(get_db)):
    job = db.get(VideoJob, job_id)
    if not job or not job.processed_video_path:
        raise HTTPException(404, "Processed video not available yet")
    full_path = APP_DIR / job.processed_video_path
    if not full_path.exists():
        raise HTTPException(404, "Processed video file missing on disk")
    return FileResponse(full_path, media_type="video/mp4", filename=full_path.name)
