"""Persisted application settings service (session-isolated)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.inspection import AppSettingsRecord
from app.schemas.inspection import AppSettingsSchema


def _get_record(db: Session, session_id: str) -> AppSettingsRecord | None:
    return db.query(AppSettingsRecord).filter(AppSettingsRecord.session_id == session_id).first()


def get_or_create_settings(db: Session, session_id: str = "local") -> AppSettingsSchema:
    """Return persisted settings for the active session, seeding defaults if empty."""
    rec = _get_record(db, session_id)
    if rec is None:
        rec = AppSettingsRecord(session_id=session_id)
        db.add(rec)
        db.commit()
        db.refresh(rec)
    return AppSettingsSchema(
        detection_sensitivity=rec.detection_sensitivity,
        registration_quality_threshold=rec.registration_quality_threshold,
        min_inspectable_area=rec.min_inspectable_area,
        overlay_opacity=rec.overlay_opacity,
        default_annotation_type=rec.default_annotation_type,
        default_inspection_mode=rec.default_inspection_mode,
        max_displacement_px=rec.max_displacement_px,
        max_size_deviation_pct=rec.max_size_deviation_pct,
        max_orientation_delta_deg=rec.max_orientation_delta_deg,
    )


def update_settings(db: Session, payload: AppSettingsSchema, session_id: str = "local") -> AppSettingsSchema:
    """Update and persist session-scoped application settings."""
    rec = _get_record(db, session_id)
    if rec is None:
        rec = AppSettingsRecord(session_id=session_id)
        db.add(rec)

    rec.detection_sensitivity = payload.detection_sensitivity
    rec.registration_quality_threshold = payload.registration_quality_threshold
    rec.min_inspectable_area = payload.min_inspectable_area
    rec.overlay_opacity = payload.overlay_opacity
    rec.default_annotation_type = payload.default_annotation_type
    rec.default_inspection_mode = payload.default_inspection_mode
    rec.max_displacement_px = payload.max_displacement_px
    rec.max_size_deviation_pct = payload.max_size_deviation_pct
    rec.max_orientation_delta_deg = payload.max_orientation_delta_deg
    rec.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(rec)
    return get_or_create_settings(db, session_id)


def reset_settings(db: Session, session_id: str = "local") -> AppSettingsSchema:
    """Restore default settings values for the active session."""
    return update_settings(db, AppSettingsSchema(), session_id)
