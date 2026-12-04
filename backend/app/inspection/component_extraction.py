"""Extract per-component masks, contours, bounding boxes, and visibility status."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import cv2
import numpy as np

from app.inspection.mask_parser import ParsedMaskData


@dataclass
class ExtractedComponent:
    """Geometric and visibility properties extracted from the CAD stencil mask."""

    name: str
    stencil_value: int
    node_id: int
    visible: bool
    visibility_reason: str
    raw_pixel_area: int
    clean_pixel_area: int
    region_count: int
    bbox: Tuple[int, int, int, int] | None  # (x, y, w, h)
    centroid: Tuple[float, float] | None
    binary_mask: np.ndarray | None
    contours_simplified: List[List[List[int]]]
    component_category: str


def _categorize_component(name: str, area: int) -> str:
    lower = name.lower()
    if area >= 80000 or any(k in lower for k in ("box", "cover", "plate", "frame", "housing")):
        return "structural"
    if "washer" in lower:
        return "washer"
    if any(k in lower for k in ("bolt", "nut", "screw", "hex")):
        return "fastener"
    return "hardware"


def extract_components(
    parsed_mask: ParsedMaskData,
    min_inspectable_area: int = 200,
    min_thickness_radius_px: float = 3.0,
) -> List[ExtractedComponent]:
    """
    Extract clean component regions from the stencil map.

    Filters out 1-2px z-buffer/anti-aliasing occlusion slivers so heavily occluded
    components are honestly marked NOT_VISIBLE instead of creating false positives.
    """
    stencil = parsed_mask.stencil_map
    results: List[ExtractedComponent] = []

    for spec in parsed_mask.components:
        raw_mask = (stencil == spec.stencil_value).astype(np.uint8)
        raw_area = int(raw_mask.sum())

        if raw_area == 0:
            results.append(
                ExtractedComponent(
                    name=spec.name,
                    stencil_value=spec.stencil_value,
                    node_id=spec.node_id,
                    visible=False,
                    visibility_reason="No pixels in CAD stencil mask for this camera view.",
                    raw_pixel_area=0,
                    clean_pixel_area=0,
                    region_count=0,
                    bbox=None,
                    centroid=None,
                    binary_mask=None,
                    contours_simplified=[],
                    component_category=_categorize_component(spec.name, 0),
                )
            )
            continue

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(raw_mask, connectivity=8)
        clean_mask = np.zeros_like(raw_mask)
        surviving_regions = 0
        min_reg_area = max(80, min(150, min_inspectable_area // 2))

        for lbl_idx in range(1, num_labels):
            reg_area = int(stats[lbl_idx, cv2.CC_STAT_AREA])
            if reg_area < min_reg_area:
                continue
            rx, ry, rw, rh, _ = stats[lbl_idx]
            patch = (labels[ry : ry + rh, rx : rx + rw] == lbl_idx).astype(np.uint8)
            dt = cv2.distanceTransform(patch, cv2.DIST_L2, 3)
            if float(dt.max()) >= min_thickness_radius_px:
                clean_mask[ry : ry + rh, rx : rx + rw][patch > 0] = 1
                surviving_regions += 1

        clean_area = int(clean_mask.sum())
        if clean_area < min_inspectable_area or surviving_regions == 0:
            results.append(
                ExtractedComponent(
                    name=spec.name,
                    stencil_value=spec.stencil_value,
                    node_id=spec.node_id,
                    visible=False,
                    visibility_reason=(
                        f"Occluded component: only {raw_area} px of sub-pixel silhouette slivers "
                        f"(clean contiguous area {clean_area} px < threshold {min_inspectable_area} px)."
                    ),
                    raw_pixel_area=raw_area,
                    clean_pixel_area=clean_area,
                    region_count=num_labels - 1,
                    bbox=None,
                    centroid=None,
                    binary_mask=None,
                    contours_simplified=[],
                    component_category=_categorize_component(spec.name, raw_area),
                )
            )
            continue

        ys, xs = np.where(clean_mask > 0)
        x1, y1, x2, y2 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
        bbox = (x1, y1, x2 - x1 + 1, y2 - y1 + 1)
        centroid = (float(xs.mean()), float(ys.mean()))

        contours, _ = cv2.findContours(clean_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        simplified: List[List[List[int]]] = []
        for cnt in contours:
            if cv2.contourArea(cnt) < 30:
                continue
            eps = max(1.5, 0.004 * cv2.arcLength(cnt, True))
            approx = cv2.approxPolyDP(cnt, eps, True)
            pts = [[int(pt[0][0]), int(pt[0][1])] for pt in approx]
            if len(pts) >= 3:
                simplified.append(pts)

        results.append(
            ExtractedComponent(
                name=spec.name,
                stencil_value=spec.stencil_value,
                node_id=spec.node_id,
                visible=True,
                visibility_reason=f"Visible across {surviving_regions} contiguous region(s) ({clean_area} px).",
                raw_pixel_area=raw_area,
                clean_pixel_area=clean_area,
                region_count=surviving_regions,
                bbox=bbox,
                centroid=centroid,
                binary_mask=clean_mask,
                contours_simplified=simplified,
                component_category=_categorize_component(spec.name, clean_area),
            )
        )

    return results
