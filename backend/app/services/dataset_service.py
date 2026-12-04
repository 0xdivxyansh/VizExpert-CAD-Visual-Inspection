"""Bundled dataset discovery, component catalog extraction, and preview generation."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np

from app.core.config import settings
from app.inspection.component_extraction import extract_components
from app.inspection.mask_parser import decode_stencil_mask
from app.schemas.inspection import DatasetComponentItem, DatasetDetail, DatasetSummary, SampleTestCase

DATASET_CATALOG_SPECS = [
    {
        "id": "synthetic_demo",
        "name": "Synthetic Demo — Mounting Bracket Assembly (Sample)",
        "description": "Non-proprietary synthetic demonstration dataset (1280x960) for public/cloud inspection testing. Contains 9 visible components and 1 occluded rear dowel.",
        "folder": "synthetic_demo",
        "cad": "FG_00.png",
        "ref_real": "BG_00.png",
        "mask": "Mask_00_00.png",
        "json": "0000.json",
        "is_synthetic": True,
        "test_cases": [
            ("bg_00", "Nominal Synthetic Bracket (All Present)", "BG_00.png", "Synthetic physical assembly with all 9 visible components present."),
            ("missing_tr", "Defective Synthetic Bracket (Missing Top-Right)", "BG_00_MissingTopRight.png", "Synthetic defect case with top-right hex bolt and washer removed."),
        ],
    },
    {
        "id": "assembly_1",
        "name": "Assembly 1 — Multi-Fastener Sheet Metal Enclosure",
        "description": "Front-angled view of painted enclosure with 5 hex bolts, 5 large washers, and 3 inner/side fasteners.",
        "folder": "assembly_1",
        "cad": "FG_00.png",
        "ref_real": "BG_00.png",
        "mask": "Mask_00_00.bmp",
        "json": "0000.json",
        "is_synthetic": False,
        "test_cases": [
            ("bg_00", "BG_00 (Complete Assembly)", "BG_00.png", "Nominal physical assembly with all visible fasteners present."),
            ("test_1", "TestImage (Missing Top-Right)", "BG_00_TestImage.png", "Missing top-right hex fastener and washer assembly."),
            ("test_2", "TestImage2 (Rotated Fastener)", "BG_00_TestImage2.png", "Rotated/shifted top-right fastener head; remains present."),
            ("test_3", "TestImage3 (Damaged Top-Left)", "BG_00_TestImage3.png", "Surface-damaged/obscured top-left fastener head; remains present."),
        ],
    },
    {
        "id": "assembly_2",
        "name": "Assembly 2 — Side Cover Mounting Plate",
        "description": "Side mounting plate with 4 M8 fasteners and 2 side-protruding M10 bolts (real photo missing 2 upper M8 bolts).",
        "folder": "assembly_2",
        "cad": "FG_00.png",
        "ref_real": None,
        "mask": "Mask_00_00.bmp",
        "json": "0000.json",
        "is_synthetic": False,
        "test_cases": [
            ("bg_00", "BG_00 (2 Upper Bolts Absent)", "BG_00.png", "Physical assembly with two upper mounting plate bolts absent."),
        ],
    },
]


def _dataset_cache_dir(dataset_id: str) -> Path:
    d = settings.storage_dir / "dataset_cache" / dataset_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ensure_preview_image(src_path: Path, dst_path: Path, max_w: int = 960) -> None:
    if dst_path.exists():
        return
    img = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if img is None:
        return
    h, w = img.shape[:2]
    if w > max_w:
        scale = max_w / float(w)
        img = cv2.resize(img, (max_w, max(1, int(h * scale))))
    cv2.imwrite(str(dst_path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def _ensure_mask_preview(stencil_map: np.ndarray, cad_path: Path, dst_path: Path, max_w: int = 960) -> None:
    if dst_path.exists():
        return
    cad = cv2.imread(str(cad_path), cv2.IMREAD_COLOR)
    if cad is None:
        return
    rng = np.random.default_rng(7)
    pal = np.zeros((256, 3), dtype=np.uint8)
    for k in range(1, 256):
        pal[k] = rng.integers(65, 255, size=3, dtype=np.uint8)
    pal[2] = [180, 140, 80]
    pal[32] = [180, 140, 80]
    vis = cv2.addWeighted(cad, 0.45, pal[stencil_map], 0.55, 0)
    h, w = vis.shape[:2]
    if w > max_w:
        scale = max_w / float(w)
        vis = cv2.resize(vis, (max_w, max(1, int(h * scale))))
    cv2.imwrite(str(dst_path), vis, [cv2.IMWRITE_JPEG_QUALITY, 88])


@lru_cache(maxsize=8)
def _load_dataset_bundle(dataset_id: str) -> Tuple[DatasetDetail, Dict[str, Path]]:
    spec = next((d for d in DATASET_CATALOG_SPECS if d["id"] == dataset_id), None)
    if spec is None:
        raise KeyError(f"Unknown dataset '{dataset_id}'.")

    ds_dir = settings.data_dir / spec["folder"]
    cad_path = ds_dir / spec["cad"]
    mask_path = ds_dir / spec["mask"]
    json_path = ds_dir / spec["json"]
    ref_path = ds_dir / spec["ref_real"] if spec["ref_real"] else None

    if not (cad_path.exists() and mask_path.exists() and json_path.exists()):
        raise FileNotFoundError(f"Dataset '{dataset_id}' files are missing under {ds_dir}.")

    parsed = decode_stencil_mask(mask_path, json_path)
    extracted = extract_components(parsed, min_inspectable_area=200)

    cache_dir = _dataset_cache_dir(dataset_id)
    _ensure_preview_image(cad_path, cache_dir / "cad_preview.jpg")
    default_real_path = ds_dir / spec["test_cases"][0][2]
    _ensure_preview_image(default_real_path, cache_dir / "real_preview.jpg")
    _ensure_mask_preview(parsed.stencil_map, cad_path, cache_dir / "mask_preview.jpg")

    cad_full = cv2.imread(str(cad_path), cv2.IMREAD_COLOR)
    crops_dir = cache_dir / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)

    file_map: Dict[str, Path] = {
        "cad": cad_path,
        "mask": mask_path,
        "json": json_path,
    }
    if ref_path and ref_path.exists():
        file_map["ref_real"] = ref_path

    test_case_items: List[SampleTestCase] = []
    for tc_id, tc_name, tc_file, tc_desc in spec["test_cases"]:
        tc_path = ds_dir / tc_file
        if tc_path.exists():
            file_map[f"test:{tc_id}"] = tc_path
            prev_name = f"tc_{tc_id}.jpg"
            _ensure_preview_image(tc_path, cache_dir / prev_name)
            test_case_items.append(
                SampleTestCase(
                    id=tc_id,
                    name=tc_name,
                    filename=tc_file,
                    description=tc_desc,
                    image_url=f"/api/datasets/{dataset_id}/files/{prev_name}",
                )
            )

    comp_items: List[DatasetComponentItem] = []
    for c in extracted:
        thumb_url = None
        if c.visible and c.bbox is not None and cad_full is not None:
            x, y, bw, bh = c.bbox
            pad = max(16, int(0.18 * max(bw, bh)))
            y1 = max(0, y - pad)
            y2 = min(cad_full.shape[0], y + bh + pad)
            x1 = max(0, x - pad)
            x2 = min(cad_full.shape[1], x + bw + pad)
            thumb_file = f"sv_{c.stencil_value}.jpg"
            thumb_path = crops_dir / thumb_file
            if not thumb_path.exists():
                crop = cad_full[y1:y2, x1:x2]
                if crop.size > 0:
                    ch, cw = crop.shape[:2]
                    s = min(1.0, 180.0 / float(max(ch, cw)))
                    resized = cv2.resize(crop, (max(1, int(cw * s)), max(1, int(ch * s))))
                    cv2.imwrite(str(thumb_path), resized, [cv2.IMWRITE_JPEG_QUALITY, 88])
            if thumb_path.exists():
                thumb_url = f"/api/datasets/{dataset_id}/files/crops/{thumb_file}"

        comp_items.append(
            DatasetComponentItem(
                stencil_value=c.stencil_value,
                node_id=c.node_id,
                name=c.name,
                component_category=c.component_category,
                visibility_status="VISIBLE" if c.visible else "NOT_VISIBLE",
                visibility_reason=c.visibility_reason,
                raw_pixel_area=c.raw_pixel_area,
                clean_pixel_area=c.clean_pixel_area,
                region_count=c.region_count,
                bbox=list(c.bbox) if c.bbox else None,
                centroid=[round(c.centroid[0], 1), round(c.centroid[1], 1)] if c.centroid else None,
                thumbnail_url=thumb_url,
            )
        )

    vis_cnt = sum(1 for c in comp_items if c.visibility_status == "VISIBLE")
    detail = DatasetDetail(
        id=dataset_id,
        name=spec["name"],
        description=spec["description"],
        resolution=f"{parsed.width} x {parsed.height}",
        total_json_components=len(comp_items),
        visible_components=vis_cnt,
        not_visible_components=len(comp_items) - vis_cnt,
        stencil_channel=parsed.stencil_channel,
        filename_mismatch_warning=parsed.filename_mismatch_warning,
        has_reference_real=bool(ref_path and ref_path.exists()),
        is_synthetic=bool(spec.get("is_synthetic", False)),
        cad_preview_url=f"/api/datasets/{dataset_id}/files/cad_preview.jpg",
        real_preview_url=f"/api/datasets/{dataset_id}/files/real_preview.jpg",
        mask_preview_url=f"/api/datasets/{dataset_id}/files/mask_preview.jpg",
        test_cases=test_case_items,
        components=comp_items,
    )
    return detail, file_map


def list_datasets() -> List[DatasetSummary]:
    """Return summaries for all available bundled datasets."""
    summaries: List[DatasetSummary] = []
    for spec in DATASET_CATALOG_SPECS:
        try:
            detail, _ = _load_dataset_bundle(spec["id"])
            summaries.append(DatasetSummary(**detail.model_dump(exclude={"components"})))
        except FileNotFoundError:
            continue
    return summaries


def get_dataset_detail(dataset_id: str) -> DatasetDetail:
    detail, _ = _load_dataset_bundle(dataset_id)
    return detail


def resolve_dataset_files(dataset_id: str, test_case_id: str | None = None) -> Dict[str, Path]:
    detail, file_map = _load_dataset_bundle(dataset_id)
    if test_case_id:
        key = f"test:{test_case_id}"
        if key not in file_map:
            raise KeyError(f"Unknown test case '{test_case_id}' for dataset '{dataset_id}'.")
        real_path = file_map[key]
        real_name = next((tc.filename for tc in detail.test_cases if tc.id == test_case_id), real_path.name)
    else:
        first_tc = detail.test_cases[0]
        real_path = file_map[f"test:{first_tc.id}"]
        real_name = first_tc.filename

    return {
        "cad": file_map["cad"],
        "real": real_path,
        "real_name": Path(real_name),
        "mask": file_map["mask"],
        "json": file_map["json"],
        "ref_real": file_map.get("ref_real"),
    }


def resolve_cached_file(dataset_id: str, rel_path: str) -> Path:
    """Safely resolve a cached preview or crop file with path traversal protection."""
    cache_dir = _dataset_cache_dir(dataset_id).resolve()
    target = (cache_dir / rel_path).resolve()
    if cache_dir not in target.parents or not target.exists() or not target.is_file():
        raise FileNotFoundError("Dataset preview artifact not found.")
    return target
