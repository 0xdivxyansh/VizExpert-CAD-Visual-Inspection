"""Inspection orchestration, background execution, session isolation, and storage persistence."""

from __future__ import annotations

import gc
import json
import shutil
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.inspection.pipeline import InspectionConfig, run_inspection_pipeline
from app.inspection.preprocessing import InputValidationError
from app.models.inspection import InspectionRecord
from app.schemas.inspection import (
    InspectionDetailResponse,
    InspectionStatusResponse,
    InspectionSummaryItem,
    OverviewMetricsResponse,
)
from app.services.dataset_service import get_dataset_detail, resolve_dataset_files
from app.services.settings_service import get_or_create_settings

_executor = ThreadPoolExecutor(max_workers=max(1, settings.cv_workers), thread_name_prefix="vizexpert-cv")


def _to_summary(rec: InspectionRecord) -> InspectionSummaryItem:
    return InspectionSummaryItem(
        id=rec.id,
        dataset_id=rec.dataset_id,
        dataset_name=rec.dataset_name,
        test_image_name=rec.test_image_name,
        inspection_mode=rec.inspection_mode,
        status=rec.status,
        progress_stage=rec.progress_stage,
        progress_pct=rec.progress_pct,
        overall_decision=rec.overall_decision,
        decision_summary=rec.decision_summary,
        duration_ms=rec.duration_ms,
        total_components=rec.total_components,
        visible_components=rec.visible_components,
        not_visible_components=rec.not_visible_components,
        present_count=rec.present_count,
        absent_count=rec.absent_count,
        uncertain_count=rec.uncertain_count,
        anomaly_count=rec.anomaly_count,
        registration_method=rec.registration_method,
        registration_quality=rec.registration_quality,
        created_at=rec.created_at,
    )


def _run_job_sync(
    inspection_id: str,
    cad_path: Path,
    real_path: Path,
    mask_path: Path,
    json_path: Path,
    ref_real_path: Path | None,
    config: InspectionConfig,
    cleanup_upload_dir: Path | None = None,
) -> None:
    db = SessionLocal()
    try:
        rec = db.get(InspectionRecord, inspection_id)
        if rec is None:
            return
        rec.status = "running"
        rec.progress_stage = "validating"
        rec.progress_pct = 5
        db.commit()

        out_dir = settings.outputs_dir / inspection_id

        def on_progress(stage: str, pct: int) -> None:
            inner_db = SessionLocal()
            try:
                r = inner_db.get(InspectionRecord, inspection_id)
                if r:
                    r.progress_stage = stage
                    r.progress_pct = pct
                    inner_db.commit()
            finally:
                inner_db.close()

        result = run_inspection_pipeline(
            cad_path=cad_path,
            real_path=real_path,
            mask_path=mask_path,
            json_path=json_path,
            output_dir=out_dir,
            config=config,
            reference_real_path=ref_real_path,
            progress_cb=on_progress,
        )

        rec = db.get(InspectionRecord, inspection_id)
        if rec is None:
            return
        summary = result["summary"]
        reg = result["registration"]

        rec.status = "completed"
        rec.progress_stage = "completed"
        rec.progress_pct = 100
        rec.inspection_mode = result["inspection_mode"]
        rec.overall_decision = result["overall_decision"]
        rec.decision_summary = result["decision_summary"]
        rec.duration_ms = result["duration_ms"]
        rec.total_components = summary["total_components"]
        rec.visible_components = summary["visible_components"]
        rec.not_visible_components = summary["not_visible_components"]
        rec.present_count = summary["present_count"]
        rec.absent_count = summary["absent_count"]
        rec.uncertain_count = summary["uncertain_count"]
        rec.anomaly_count = summary["anomaly_count"]
        rec.registration_method = reg["method"]
        rec.registration_quality = reg["quality_score"]
        rec.registration_reliable = 1 if reg["is_reliable"] else 0
        rec.output_rel_dir = inspection_id
        rec.result_json = json.dumps(result)
        db.commit()
    except InputValidationError as exc:
        rec = db.get(InspectionRecord, inspection_id)
        if rec:
            rec.status = "failed"
            rec.progress_stage = "failed"
            rec.error_message = str(exc)
            db.commit()
    except Exception:
        rec = db.get(InspectionRecord, inspection_id)
        if rec:
            rec.status = "failed"
            rec.progress_stage = "failed"
            rec.error_message = "Inspection pipeline failed while processing input images."
            db.commit()
    finally:
        db.close()
        if cleanup_upload_dir is not None and cleanup_upload_dir.exists():
            shutil.rmtree(cleanup_upload_dir, ignore_errors=True)
        gc.collect()


def create_and_start_inspection(
    db: Session,
    session_id: str,
    dataset_id: str,
    dataset_name: str,
    test_image_name: str,
    cad_path: Path,
    real_path: Path,
    mask_path: Path,
    json_path: Path,
    ref_real_path: Path | None,
    inspection_mode: str | None = None,
    sensitivity: float | None = None,
    manual_anchors: list | None = None,
    run_sync: bool = False,
    cleanup_upload_dir: Path | None = None,
) -> InspectionSummaryItem:
    """Create database record and enqueue (or synchronously execute) CV inspection."""
    saved_settings = get_or_create_settings(db, session_id)
    mode = inspection_mode or saved_settings.default_inspection_mode
    sens = sensitivity if sensitivity is not None else saved_settings.detection_sensitivity

    if mode == "reference_assisted" and ref_real_path is None:
        mode = "cad_to_real"

    cfg = InspectionConfig(
        inspection_mode=mode,
        sensitivity=float(sens),
        registration_quality_threshold=saved_settings.registration_quality_threshold,
        min_inspectable_area=saved_settings.min_inspectable_area,
        max_displacement_px=saved_settings.max_displacement_px,
        max_size_deviation_pct=saved_settings.max_size_deviation_pct,
        max_orientation_delta_deg=saved_settings.max_orientation_delta_deg,
        manual_anchors=manual_anchors,
    )

    inspection_id = str(uuid.uuid4())[:12]
    rec = InspectionRecord(
        id=inspection_id,
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        test_image_name=test_image_name,
        inspection_mode=mode,
        status="pending",
        progress_stage="queued",
        progress_pct=0,
        config_json=json.dumps(
            {
                "inspection_mode": mode,
                "sensitivity": cfg.sensitivity,
                "registration_quality_threshold": cfg.registration_quality_threshold,
                "min_inspectable_area": cfg.min_inspectable_area,
                "max_displacement_px": cfg.max_displacement_px,
                "max_size_deviation_pct": cfg.max_size_deviation_pct,
                "max_orientation_delta_deg": cfg.max_orientation_delta_deg,
            }
        ),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if run_sync:
        _run_job_sync(
            inspection_id, cad_path, real_path, mask_path, json_path, ref_real_path, cfg, cleanup_upload_dir
        )
        db.refresh(rec)
    else:
        _executor.submit(
            _run_job_sync,
            inspection_id,
            cad_path,
            real_path,
            mask_path,
            json_path,
            ref_real_path,
            cfg,
            cleanup_upload_dir,
        )

    return _to_summary(rec)


def create_sample_inspection(
    db: Session,
    session_id: str,
    dataset_id: str,
    test_case_id: str | None = None,
    inspection_mode: str | None = None,
    sensitivity: float | None = None,
    run_sync: bool = False,
) -> InspectionSummaryItem:
    detail = get_dataset_detail(dataset_id)
    files = resolve_dataset_files(dataset_id, test_case_id)
    return create_and_start_inspection(
        db=db,
        session_id=session_id,
        dataset_id=dataset_id,
        dataset_name=detail.name,
        test_image_name=str(files["real_name"]),
        cad_path=files["cad"],
        real_path=files["real"],
        mask_path=files["mask"],
        json_path=files["json"],
        ref_real_path=files.get("ref_real"),
        inspection_mode=inspection_mode,
        sensitivity=sensitivity,
        run_sync=run_sync,
    )


def _get_owned_record(db: Session, inspection_id: str, session_id: str) -> InspectionRecord | None:
    rec = db.get(InspectionRecord, inspection_id)
    if rec is None:
        return None
    if rec.session_id != session_id:
        return None
    return rec


def list_inspections(
    db: Session,
    session_id: str,
    search: str | None = None,
    decision: str | None = None,
    dataset_id: str | None = None,
    limit: int = 100,
) -> List[InspectionSummaryItem]:
    q = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.session_id == session_id)
        .order_by(desc(InspectionRecord.created_at))
    )
    if decision and decision != "ALL":
        q = q.filter(InspectionRecord.overall_decision == decision)
    if dataset_id and dataset_id != "ALL":
        q = q.filter(InspectionRecord.dataset_id == dataset_id)
    rows = q.limit(limit).all()
    if search:
        s = search.strip().lower()
        rows = [
            r
            for r in rows
            if s in r.id.lower() or s in r.dataset_name.lower() or s in r.test_image_name.lower()
        ]
    return [_to_summary(r) for r in rows]


def get_inspection_status(db: Session, inspection_id: str, session_id: str) -> InspectionStatusResponse | None:
    rec = _get_owned_record(db, inspection_id, session_id)
    if rec is None:
        return None
    return InspectionStatusResponse(
        id=rec.id,
        status=rec.status,
        progress_stage=rec.progress_stage,
        progress_pct=rec.progress_pct,
        error_message=rec.error_message,
    )


def get_inspection_detail(db: Session, inspection_id: str, session_id: str) -> InspectionDetailResponse | None:
    rec = _get_owned_record(db, inspection_id, session_id)
    if rec is None:
        return None
    parsed_res: Dict[str, Any] = json.loads(rec.result_json) if rec.result_json else {}
    parsed_cfg: Dict[str, Any] = json.loads(rec.config_json) if rec.config_json else {}

    artifacts = {}
    for k, fname in parsed_res.get("artifacts", {}).items():
        artifacts[k] = f"/api/inspections/{rec.id}/artifacts/{fname}"

    components = parsed_res.get("components", [])
    for c in components:
        sv = c["stencil_value"]
        if c["visibility_status"] == "VISIBLE":
            c["cad_crop_url"] = f"/api/inspections/{rec.id}/artifacts/crops/sv_{sv}_cad.jpg"
            c["real_crop_url"] = f"/api/inspections/{rec.id}/artifacts/crops/sv_{sv}_real.jpg"

    return InspectionDetailResponse(
        **_to_summary(rec).model_dump(),
        error_message=rec.error_message,
        image_dimensions=parsed_res.get("image_dimensions", {}),
        mask_metadata=parsed_res.get("mask_metadata", {}),
        registration=parsed_res.get("registration", {}),
        config=parsed_cfg,
        artifacts=artifacts,
        components=components,
    )


def delete_inspection(db: Session, inspection_id: str, session_id: str) -> bool:
    rec = _get_owned_record(db, inspection_id, session_id)
    if rec is None:
        return False
    out_dir = settings.outputs_dir / inspection_id
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)
    db.delete(rec)
    db.commit()
    return True


def verify_artifact_ownership(db: Session, inspection_id: str, session_id: str) -> bool:
    return _get_owned_record(db, inspection_id, session_id) is not None


def resolve_inspection_artifact(inspection_id: str, rel_path: str) -> Path:
    base_dir = (settings.outputs_dir / inspection_id).resolve()
    target = (base_dir / rel_path).resolve()
    if base_dir not in target.parents or not target.exists() or not target.is_file():
        raise FileNotFoundError("Inspection artifact not found.")
    return target


def get_overview_metrics(db: Session, session_id: str) -> OverviewMetricsResponse:
    completed = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.session_id == session_id, InspectionRecord.status == "completed")
        .order_by(desc(InspectionRecord.created_at))
        .all()
    )
    passed = sum(1 for r in completed if r.overall_decision == "PASS")
    failed = sum(1 for r in completed if r.overall_decision == "FAIL")
    review = sum(1 for r in completed if r.overall_decision == "REVIEW")

    total_present = sum(r.present_count for r in completed)
    total_absent = sum(r.absent_count for r in completed)
    total_uncertain = sum(r.uncertain_count for r in completed)
    total_anomalies = sum(r.anomaly_count for r in completed)
    total_eval = sum(r.visible_components for r in completed)

    status_dist = [
        {"name": "Present", "value": total_present, "color": "#15803D"},
        {"name": "Absent", "value": total_absent, "color": "#DC2626"},
        {"name": "Uncertain", "value": total_uncertain, "color": "#B7791F"},
        {"name": "Anomalies", "value": total_anomalies, "color": "#D97706"},
    ]

    ds_buckets: Dict[str, Dict[str, Any]] = {}
    for r in completed:
        b = ds_buckets.setdefault(
            r.dataset_name,
            {"dataset": r.dataset_name.split("—")[0].strip(), "present": 0, "absent": 0, "anomalies": 0},
        )
        b["present"] += r.present_count
        b["absent"] += r.absent_count
        b["anomalies"] += r.anomaly_count

    return OverviewMetricsResponse(
        total_inspections=len(completed),
        passed_count=passed,
        failed_count=failed,
        review_count=review,
        total_components_evaluated=total_eval,
        total_present_findings=total_present,
        total_absent_findings=total_absent,
        total_uncertain_findings=total_uncertain,
        total_anomaly_findings=total_anomalies,
        recent_inspections=[_to_summary(r) for r in completed[:8]],
        status_distribution=status_dist,
        defect_by_dataset=list(ds_buckets.values()),
    )
