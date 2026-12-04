"""Pydantic schemas for API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    datasets_available: int
    database_connected: bool
    public_demo_mode: bool = False
    ephemeral_storage: bool = False
    storage_backend: str = "sqlite"


class SampleTestCase(BaseModel):
    id: str
    name: str
    filename: str
    description: str
    image_url: str


class DatasetSummary(BaseModel):
    id: str
    name: str
    description: str
    resolution: str
    total_json_components: int
    visible_components: int
    not_visible_components: int
    stencil_channel: str
    filename_mismatch_warning: Optional[str] = None
    has_reference_real: bool
    is_synthetic: bool = False
    cad_preview_url: str
    real_preview_url: str
    mask_preview_url: str
    test_cases: List[SampleTestCase]


class DatasetComponentItem(BaseModel):
    stencil_value: int
    node_id: int
    name: str
    component_category: str
    visibility_status: str
    visibility_reason: str
    raw_pixel_area: int
    clean_pixel_area: int
    region_count: int
    bbox: Optional[List[int]] = None
    centroid: Optional[List[float]] = None
    thumbnail_url: Optional[str] = None


class DatasetDetail(DatasetSummary):
    components: List[DatasetComponentItem]


class AppSettingsSchema(BaseModel):
    detection_sensitivity: float = Field(0.5, ge=0.0, le=1.0)
    registration_quality_threshold: float = Field(0.35, ge=0.05, le=0.95)
    min_inspectable_area: int = Field(200, ge=25, le=5000)
    overlay_opacity: float = Field(0.55, ge=0.1, le=1.0)
    default_annotation_type: str = Field("both", pattern="^(boxes|contours|both)$")
    default_inspection_mode: str = Field("cad_to_real", pattern="^(cad_to_real|reference_assisted)$")
    max_displacement_px: float = Field(15.0, ge=1.0, le=150.0)
    max_size_deviation_pct: float = Field(20.0, ge=1.0, le=100.0)
    max_orientation_delta_deg: float = Field(15.0, ge=1.0, le=90.0)


class InspectionStatusResponse(BaseModel):
    id: str
    status: str
    progress_stage: str
    progress_pct: int
    error_message: Optional[str] = None


class InspectionSummaryItem(BaseModel):
    id: str
    dataset_id: str
    dataset_name: str
    test_image_name: str
    inspection_mode: str
    status: str
    progress_stage: str
    progress_pct: int
    overall_decision: Optional[str] = None
    decision_summary: Optional[str] = None
    duration_ms: int
    total_components: int
    visible_components: int
    not_visible_components: int
    present_count: int
    absent_count: int
    uncertain_count: int
    anomaly_count: int
    registration_method: Optional[str] = None
    registration_quality: float
    created_at: datetime


class InspectionDetailResponse(InspectionSummaryItem):
    error_message: Optional[str] = None
    image_dimensions: Dict[str, int] = Field(default_factory=dict)
    mask_metadata: Dict[str, Any] = Field(default_factory=dict)
    registration: Dict[str, Any] = Field(default_factory=dict)
    config: Dict[str, Any] = Field(default_factory=dict)
    artifacts: Dict[str, str] = Field(default_factory=dict)
    components: List[Dict[str, Any]] = Field(default_factory=list)


class OverviewMetricsResponse(BaseModel):
    total_inspections: int
    passed_count: int
    failed_count: int
    review_count: int
    total_components_evaluated: int
    total_present_findings: int
    total_absent_findings: int
    total_uncertain_findings: int
    total_anomaly_findings: int
    recent_inspections: List[InspectionSummaryItem]
    status_distribution: List[Dict[str, Any]]
    defect_by_dataset: List[Dict[str, Any]]
