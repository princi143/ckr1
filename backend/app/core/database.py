"""SQLAlchemy engine/session setup + ORM models for CHAKRAVYUH."""
from __future__ import annotations

import datetime as dt
import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from app.core.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # needed for SQLite + FastAPI threadpool
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class EventSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Event(Base):
    """A unified timeline row for every module (gesture, intrusion, video, personnel)."""

    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    module = Column(String(32), index=True, nullable=False)  # gesture | intrusion | video | personnel
    event_type = Column(String(64), nullable=False)
    severity = Column(String(16), default=EventSeverity.INFO.value, nullable=False)
    message = Column(Text, nullable=False)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=True)
    source = Column(String(128), nullable=True)  # e.g. "webcam-0", filename, etc.
    snapshot_path = Column(String(512), nullable=True)  # relative path under /static
    meta_json = Column(Text, nullable=True)  # arbitrary JSON blob for extra detail
    created_at = Column(DateTime, default=dt.datetime.utcnow, index=True)

    zone = relationship("Zone", back_populates="events")


class Zone(Base):
    """A restricted polygon zone defined in normalized (0-1) image coordinates."""

    __tablename__ = "zones"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    points_json = Column(Text, nullable=False)  # JSON list of [x, y] normalized points
    camera_source = Column(String(128), default="default", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    events = relationship("Event", back_populates="zone")


class Personnel(Base):
    """Authorized personnel registry entry, enrolled via one or more face photos."""

    __tablename__ = "personnel"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    role = Column(String(128), nullable=True)
    badge_id = Column(String(64), nullable=True, unique=False)
    label_id = Column(Integer, unique=True, nullable=False)  # int label used by LBPH recognizer
    photo_count = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class VideoJob(Base):
    """A CCTV footage upload + analysis job."""

    __tablename__ = "video_jobs"

    id = Column(Integer, primary_key=True, index=True)
    original_filename = Column(String(256), nullable=False)
    stored_filename = Column(String(256), nullable=False)
    status = Column(String(32), default="queued", nullable=False)  # queued|processing|done|error
    progress = Column(Float, default=0.0, nullable=False)
    total_frames = Column(Integer, default=0, nullable=False)
    processed_frames = Column(Integer, default=0, nullable=False)
    fps = Column(Float, default=0.0, nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    summary_json = Column(Text, nullable=True)  # counts, event timeline, etc.
    processed_video_path = Column(String(512), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(64), primary_key=True)
    value = Column(Text, nullable=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def db_session() -> Session:
    return SessionLocal()
