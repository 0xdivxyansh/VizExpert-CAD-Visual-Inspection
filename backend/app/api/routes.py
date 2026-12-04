"""FastAPI REST endpoints with session isolation, upload safety, and rate limits."""

from __future__ import annotations

import json
import re
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.schemas.inspection import (
    AppSettingsSchema,
    DatasetDetail,
    DatasetSummary,
    HealthResponse,
    InspectionDetailResponse,
    InspectionStatusResponse,
    InspectionSummaryItem,
    OverviewMetricsResponse,
)
from app.services.dataset_service import (
    get_dataset_detail,
    list_datasets,
    resolve_cached_file,
)
from app.services.inspection_service import (
    create_and_start_inspection,
    create_sample_inspection,
    delete_inspection,
    get_inspection_detail,
    get_inspection_status,
    get_overview_metrics,
    list_inspections,
    resolve_inspection_artifact,
    verify_artifact_ownership,
)
from app.services.report_service import generate_csv_bytes, generate_json_bytes, generate_pdf_bytes
from app.services.settings_service import get_or_create_settings, reset_settings, update_settings

router = APIRouter(prefix="/api", tags=["VizExpert API"])

ALLOWED_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
ALLOWED_JSON_EXT = {".json"}
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _get_session_id(request: Request, sid: Optional[str] = Query(None)) -> str:
    """Resolve and validate the caller's session token for isolated history & uploads."""
    candidate = (
        request.headers.get("X-VizExpert-Session")
        or sid
        or request.cookies.get("vizexpert_session")
    )
    if candidate:
        cleaned = candidate.strip()
        if not SESSION_RE.match(cleaned):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid session identifier format.")
        return cleaned
    if settings.public_demo_mode:
        # Anonymous requests without a session token are isolated to an unshared ephemeral key
        return f"anon_{uuid.uuid4().hex[:12]}"
    return "local"


def _enforce_rate_limit(request: Request, session_id: str) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"{client_ip}:{session_id}"
    now = time.monotonic()
    q = _rate_buckets[key]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= settings.max_inspections_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Inspection rate limit exceeded. Please wait before submitting another job.",
        )
    q.append(now)


async def _save_upload(upload: UploadFile, dest_dir: Path, slot: str, allowed_exts: set[str]) -> Path:
    raw_name = Path(upload.filename or f"{slot}.bin").name
    ext = Path(raw_name).suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}' for {slot}. Allowed: {sorted(allowed_exts)}",
        )
    content = await upload.read()
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Uploaded file '{raw_name}' is empty.")
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File '{raw_name}' exceeds maximum size of {settings.max_upload_size_bytes // (1024 * 1024)} MB.",
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{slot}_{re.sub(r'[^A-Za-z0-9._-]', '_', raw_name)}"
    out_path = (dest_dir / safe_name).resolve()
    if dest_dir.resolve() not in out_path.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload filename.")
    out_path.write_bytes(content)
    return out_path


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        datasets_available=len(list_datasets()),
        database_connected=db_ok,
        public_demo_mode=settings.public_demo_mode,
        ephemeral_storage=settings.ephemeral_storage,
        storage_backend=settings.storage_backend,
    )


@router.get("/overview", response_model=OverviewMetricsResponse)
def overview_metrics(
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> OverviewMetricsResponse:
    return get_overview_metrics(db, session_id)


@router.get("/datasets", response_model=List[DatasetSummary])
def api_list_datasets() -> List[DatasetSummary]:
    return list_datasets()


@router.get("/datasets/{dataset_id}", response_model=DatasetDetail)
def api_get_dataset(dataset_id: str) -> DatasetDetail:
    try:
        return get_dataset_detail(dataset_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/components")
def api_get_dataset_components(dataset_id: str):
    try:
        return get_dataset_detail(dataset_id).components
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/{dataset_id}/files/{file_path:path}")
def api_get_dataset_file(dataset_id: str, file_path: str):
    try:
        target = resolve_cached_file(dataset_id, file_path)
        return FileResponse(path=str(target))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/inspections", response_model=InspectionSummaryItem, status_code=status.HTTP_201_CREATED)
async def api_create_inspection(
    request: Request,
    dataset_id: Optional[str] = Form(None),
    test_case_id: Optional[str] = Form(None),
    inspection_mode: Optional[str] = Form(None),
    sensitivity: Optional[float] = Form(None),
    manual_anchors_json: Optional[str] = Form(None),
    run_sync: bool = Form(False),
    cad_image: Optional[UploadFile] = File(None),
    real_image: Optional[UploadFile] = File(None),
    mask_image: Optional[UploadFile] = File(None),
    component_json: Optional[UploadFile] = File(None),
    reference_image: Optional[UploadFile] = File(None),
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> InspectionSummaryItem:
    _enforce_rate_limit(request, session_id)

    anchors = None
    if manual_anchors_json:
        try:
            anchors = json.loads(manual_anchors_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="Invalid manual_anchors_json.") from exc

    if any(f is not None for f in (cad_image, real_image, mask_image, component_json)):
        if not all(f is not None for f in (cad_image, real_image, mask_image, component_json)):
            raise HTTPException(
                status_code=400,
                detail="Custom upload requires CAD image, real image, mask image, and JSON mapping together.",
            )
        upload_id = f"up_{str(uuid.uuid4())[:10]}"
        up_dir = settings.uploads_dir / upload_id
        cad_p = await _save_upload(cad_image, up_dir, "cad", ALLOWED_IMAGE_EXT)  # type: ignore[arg-type]
        real_p = await _save_upload(real_image, up_dir, "real", ALLOWED_IMAGE_EXT)  # type: ignore[arg-type]
        mask_p = await _save_upload(mask_image, up_dir, "mask", ALLOWED_IMAGE_EXT)  # type: ignore[arg-type]
        json_p = await _save_upload(component_json, up_dir, "mapping", ALLOWED_JSON_EXT)  # type: ignore[arg-type]
        ref_p = (
            await _save_upload(reference_image, up_dir, "ref", ALLOWED_IMAGE_EXT)
            if reference_image is not None
            else None
        )
        return create_and_start_inspection(
            db=db,
            session_id=session_id,
            dataset_id="custom_upload",
            dataset_name=f"Custom Upload ({Path(real_image.filename or 'real').stem})",  # type: ignore[union-attr]
            test_image_name=Path(real_image.filename or "uploaded_real.png").name,  # type: ignore[union-attr]
            cad_path=cad_p,
            real_path=real_p,
            mask_path=mask_p,
            json_path=json_p,
            ref_real_path=ref_p,
            inspection_mode=inspection_mode,
            sensitivity=sensitivity,
            manual_anchors=anchors,
            run_sync=run_sync,
            cleanup_upload_dir=up_dir if settings.public_demo_mode or settings.ephemeral_storage else None,
        )

    if not dataset_id:
        raise HTTPException(status_code=400, detail="Provide either dataset_id or custom upload files.")

    try:
        return create_sample_inspection(
            db=db,
            session_id=session_id,
            dataset_id=dataset_id,
            test_case_id=test_case_id,
            inspection_mode=inspection_mode,
            sensitivity=sensitivity,
            run_sync=run_sync,
        )
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/inspections", response_model=List[InspectionSummaryItem])
def api_list_inspections(
    search: Optional[str] = Query(None),
    decision: Optional[str] = Query(None),
    dataset_id: Optional[str] = Query(None),
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> List[InspectionSummaryItem]:
    return list_inspections(db, session_id=session_id, search=search, decision=decision, dataset_id=dataset_id)


@router.get("/inspections/{inspection_id}", response_model=InspectionDetailResponse)
def api_get_inspection(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> InspectionDetailResponse:
    detail = get_inspection_detail(db, inspection_id, session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Inspection '{inspection_id}' not found.")
    return detail


@router.get("/inspections/{inspection_id}/status", response_model=InspectionStatusResponse)
def api_get_inspection_status(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> InspectionStatusResponse:
    st = get_inspection_status(db, inspection_id, session_id)
    if st is None:
        raise HTTPException(status_code=404, detail=f"Inspection '{inspection_id}' not found.")
    return st


@router.get("/inspections/{inspection_id}/components")
def api_get_inspection_components(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
):
    detail = get_inspection_detail(db, inspection_id, session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Inspection '{inspection_id}' not found.")
    return detail.components


@router.delete("/inspections/{inspection_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_inspection(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> Response:
    if not delete_inspection(db, inspection_id, session_id):
        raise HTTPException(status_code=404, detail=f"Inspection '{inspection_id}' not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/inspections/{inspection_id}/artifacts/{artifact_path:path}")
def api_get_artifact(
    inspection_id: str,
    artifact_path: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
):
    if not verify_artifact_ownership(db, inspection_id, session_id):
        raise HTTPException(status_code=404, detail="Inspection artifact not found.")
    try:
        target = resolve_inspection_artifact(inspection_id, artifact_path)
        return FileResponse(path=str(target))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/inspections/{inspection_id}/report/pdf")
def api_download_pdf(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
):
    detail = get_inspection_detail(db, inspection_id, session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    if detail.status != "completed":
        raise HTTPException(status_code=409, detail="Inspection is not completed yet.")
    pdf_bytes = generate_pdf_bytes(detail.model_dump(), settings.outputs_dir / inspection_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="vizexpert_{inspection_id}_report.pdf"'},
    )


@router.get("/inspections/{inspection_id}/report/csv")
def api_download_csv(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
):
    detail = get_inspection_detail(db, inspection_id, session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    if detail.status != "completed":
        raise HTTPException(status_code=409, detail="Inspection is not completed yet.")
    csv_bytes = generate_csv_bytes(detail.model_dump())
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="vizexpert_{inspection_id}_components.csv"'},
    )


@router.get("/inspections/{inspection_id}/report/json")
def api_download_json(
    inspection_id: str,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
):
    detail = get_inspection_detail(db, inspection_id, session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    if detail.status != "completed":
        raise HTTPException(status_code=409, detail="Inspection is not completed yet.")
    json_bytes = generate_json_bytes(detail.model_dump())
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="vizexpert_{inspection_id}_report.json"'},
    )


@router.get("/settings", response_model=AppSettingsSchema)
def api_get_settings(
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> AppSettingsSchema:
    return get_or_create_settings(db, session_id)


@router.put("/settings", response_model=AppSettingsSchema)
def api_update_settings(
    payload: AppSettingsSchema,
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> AppSettingsSchema:
    return update_settings(db, payload, session_id)


@router.post("/settings/reset", response_model=AppSettingsSchema)
def api_reset_settings(
    session_id: str = Depends(_get_session_id),
    db: Session = Depends(get_db),
) -> AppSettingsSchema:
    return reset_settings(db, session_id)
