"""SQLAlchemy ORM models for inspections, component findings, and persisted settings."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class InspectionRecord(Base):
    """Persisted industrial inspection job and summary metadata."""

    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), default="local", index=True)
    dataset_id: Mapped[str] = mapped_column(String(120), index=True)
    dataset_name: Mapped[str] = mapped_column(String(200))
    test_image_name: Mapped[str] = mapped_column(String(200))
    inspection_mode: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending | running | completed | failed
    progress_stage: Mapped[str] = mapped_column(String(40), default="queued")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    overall_decision: Mapped[str | None] = mapped_column(String(20), nullable=True)  # PASS | REVIEW | FAIL
    decision_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)

    total_components: Mapped[int] = mapped_column(Integer, default=0)
    visible_components: Mapped[int] = mapped_column(Integer, default=0)
    not_visible_components: Mapped[int] = mapped_column(Integer, default=0)
    present_count: Mapped[int] = mapped_column(Integer, default=0)
    absent_count: Mapped[int] = mapped_column(Integer, default=0)
    uncertain_count: Mapped[int] = mapped_column(Integer, default=0)
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0)

    registration_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    registration_quality: Mapped[float] = mapped_column(Float, default=0.0)
    registration_reliable: Mapped[int] = mapped_column(Integer, default=1)

    config_json: Mapped[str] = mapped_column(Text, default="{}")
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_rel_dir: Mapped[str] = mapped_column(String(255), default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )


class AppSettingsRecord(Base):
    """Persisted inspection configuration and geometric tolerance defaults (scoped per session)."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), default="local", index=True)
    detection_sensitivity: Mapped[float] = mapped_column(Float, default=0.5)
    registration_quality_threshold: Mapped[float] = mapped_column(Float, default=0.35)
    min_inspectable_area: Mapped[int] = mapped_column(Integer, default=200)
    overlay_opacity: Mapped[float] = mapped_column(Float, default=0.55)
    default_annotation_type: Mapped[str] = mapped_column(String(32), default="both")  # boxes | contours | both
    default_inspection_mode: Mapped[str] = mapped_column(String(32), default="cad_to_real")
    max_displacement_px: Mapped[float] = mapped_column(Float, default=15.0)
    max_size_deviation_pct: Mapped[float] = mapped_column(Float, default=20.0)
    max_orientation_delta_deg: Mapped[float] = mapped_column(Float, default=15.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
