"""End-to-end hybrid computer vision inspection pipeline orchestrator."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.inspection.component_extraction import extract_components
from app.inspection.feature_extraction import extract_component_features
from app.inspection.geometric_analysis import measure_component_geometry
from app.inspection.mask_parser import decode_stencil_mask
from app.inspection.preprocessing import (
    load_color_image,
    prepare_image_bundle,
    validate_same_resolution,
)
from app.inspection.presence_detection import (
    attach_geometric_anomalies,
    compute_overall_decision,
    decide_component_status,
)
from app.inspection.registration import register_cad_to_real, register_test_to_reference
from app.inspection.visualization import render_annotated_outputs


@dataclass
class InspectionConfig:
    """Configurable CV thresholds and execution options."""

    inspection_mode: str = "cad_to_real"  # "cad_to_real" | "reference_assisted"
    sensitivity: float = 0.5
    registration_quality_threshold: float = 0.35
    min_inspectable_area: int = 200
    max_displacement_px: float = 15.0
    max_size_deviation_pct: float = 20.0
    max_orientation_delta_deg: float = 15.0
    manual_anchors: Optional[List[Tuple[Tuple[float, float], Tuple[float, float]]]] = None


ProgressCallback = Optional[Callable[[str, int], None]]


def run_inspection_pipeline(
    cad_path: str | Path,
    real_path: str | Path,
    mask_path: str | Path,
    json_path: str | Path,
    output_dir: str | Path,
    config: InspectionConfig | None = None,
    reference_real_path: str | Path | None = None,
    progress_cb: ProgressCallback = None,
) -> Dict[str, Any]:
    """Execute Stages A-H and return structured inspection results."""
    t0 = time.perf_counter()
    cfg = config or InspectionConfig()

    def _emit(stage: str, pct: int) -> None:
        if progress_cb:
            progress_cb(stage, pct)

    # Stage A & B: Input Validation + Non-Destructive Preprocessing
    _emit("validating", 10)
    cad_bgr, cad_has_a, cad_a = load_color_image(cad_path, "CAD reference image")
    real_bgr, real_has_a, real_a = load_color_image(real_path, "real assembly image")
    parsed_mask = decode_stencil_mask(mask_path, json_path)

    validate_same_resolution((cad_bgr.shape[0], cad_bgr.shape[1]), (parsed_mask.height, parsed_mask.width), "CAD image", "CAD mask")
    validate_same_resolution((real_bgr.shape[0], real_bgr.shape[1]), (parsed_mask.height, parsed_mask.width), "Real image", "CAD mask")

    cad_bundle = prepare_image_bundle(cad_bgr, cad_has_a, cad_a)
    real_bundle = prepare_image_bundle(real_bgr, real_has_a, real_a)

    ref_bundle = None
    active_mode = cfg.inspection_mode
    if active_mode == "reference_assisted" and reference_real_path:
        ref_bgr, ref_has_a, ref_a = load_color_image(reference_real_path, "verified real reference image")
        validate_same_resolution((ref_bgr.shape[0], ref_bgr.shape[1]), (parsed_mask.height, parsed_mask.width), "Reference image", "CAD mask")
        ref_bundle = prepare_image_bundle(ref_bgr, ref_has_a, ref_a)
    elif active_mode == "reference_assisted" and not reference_real_path:
        active_mode = "cad_to_real"

    # Stage C: CAD Mask Component Extraction
    _emit("extracting", 28)
    extracted = extract_components(
        parsed_mask,
        min_inspectable_area=cfg.min_inspectable_area,
    )

    # Stage D: Image Registration
    _emit("registering", 48)
    reg = register_cad_to_real(
        cad_bundle,
        real_bundle,
        parsed_mask.stencil_map,
        quality_threshold=cfg.registration_quality_threshold,
        manual_anchors=cfg.manual_anchors,
    )

    aligned_ref_bundle = None
    if ref_bundle is not None:
        H_test_to_ref, inliers = register_test_to_reference(ref_bundle, real_bundle)
        reg.ref_to_test_matrix = H_test_to_ref
        reg.ref_inliers = inliers
        if inliers >= 12:
            # Warp reference onto real test image frame for pixel-accurate component comparison
            H_ref_to_test = np.linalg.inv(H_test_to_ref)
            ref_warped_bgr = cv2.warpPerspective(ref_bundle.raw_bgr, H_ref_to_test, (real_bundle.width, real_bundle.height))
            aligned_ref_bundle = prepare_image_bundle(ref_warped_bgr)
        else:
            aligned_ref_bundle = ref_bundle

    # Stage E & F: Component Presence Detection & Decision Engine
    _emit("comparing", 70)
    real_edges_dil = cv2.dilate(real_bundle.edges, np.ones((11, 11), np.uint8))

    component_results: List[Dict[str, Any]] = []
    decisions_list = []

    for comp in extracted:
        if not comp.visible:
            dec = decide_component_status(comp, None, reg, sensitivity=cfg.sensitivity)
            decisions_list.append(dec)
            component_results.append(
                {
                    "name": comp.name,
                    "stencil_value": comp.stencil_value,
                    "node_id": comp.node_id,
                    "component_category": comp.component_category,
                    "visibility_status": "NOT_VISIBLE",
                    "presence_status": dec.presence_status,
                    "anomalies": dec.anomalies,
                    "evidence_score": 0.0,
                    "raw_pixel_area": comp.raw_pixel_area,
                    "clean_pixel_area": comp.clean_pixel_area,
                    "region_count": comp.region_count,
                    "cad_bbox": None,
                    "real_bbox": None,
                    "cad_centroid": None,
                    "real_centroid": None,
                    "cad_contours": [],
                    "real_contours": [],
                    "detection_explanation": dec.explanation,
                    "registration_quality": round(reg.quality_score, 3),
                    "measurement_availability": "UNAVAILABLE",
                    "geometry": {
                        "availability_reason": "Component is not visible in this camera view.",
                    },
                    "features": {},
                }
            )
            continue

        feat = extract_component_features(
            comp=comp,
            cad=cad_bundle,
            real=real_bundle,
            warp_3x3=reg.matrix_3x3,
            real_edges_dil=real_edges_dil,
            reference=aligned_ref_bundle,
        )
        dec = decide_component_status(comp, feat, reg, sensitivity=cfg.sensitivity)
        geom = measure_component_geometry(
            comp=comp,
            feat=feat,
            cad=cad_bundle,
            real=real_bundle,
            warp_3x3=reg.matrix_3x3,
            presence_status=dec.presence_status,
            registration_reliable=reg.is_reliable,
            max_displacement_px=cfg.max_displacement_px,
            max_size_deviation_pct=cfg.max_size_deviation_pct,
            max_orientation_delta_deg=cfg.max_orientation_delta_deg,
        )
        dec = attach_geometric_anomalies(dec, geom)
        decisions_list.append(dec)

        component_results.append(
            {
                "name": comp.name,
                "stencil_value": comp.stencil_value,
                "node_id": comp.node_id,
                "component_category": comp.component_category,
                "visibility_status": "VISIBLE",
                "presence_status": dec.presence_status,
                "anomalies": dec.anomalies,
                "evidence_score": round(feat.evidence_score, 3),
                "raw_pixel_area": comp.raw_pixel_area,
                "clean_pixel_area": comp.clean_pixel_area,
                "region_count": comp.region_count,
                "cad_bbox": list(comp.bbox) if comp.bbox else None,
                "real_bbox": list(feat.projected_bbox),
                "cad_centroid": [round(comp.centroid[0], 1), round(comp.centroid[1], 1)] if comp.centroid else None,
                "real_centroid": [round(feat.projected_centroid[0], 1), round(feat.projected_centroid[1], 1)],
                "cad_contours": comp.contours_simplified,
                "real_contours": feat.projected_contours or [],
                "detection_explanation": dec.explanation,
                "registration_quality": round(reg.quality_score, 3),
                "measurement_availability": geom.measurement_availability,
                "geometry": {
                    "availability_reason": geom.availability_reason,
                    "dx_px": geom.dx_px,
                    "dy_px": geom.dy_px,
                    "displacement_px": geom.displacement_px,
                    "cad_width_px": geom.cad_width_px,
                    "cad_height_px": geom.cad_height_px,
                    "observed_width_px": geom.observed_width_px,
                    "observed_height_px": geom.observed_height_px,
                    "size_deviation_pct": geom.size_deviation_pct,
                    "cad_orientation_deg": geom.cad_orientation_deg,
                    "observed_orientation_deg": geom.observed_orientation_deg,
                    "orientation_delta_deg": geom.orientation_delta_deg,
                    "tolerance_violations": geom.tolerance_violations or [],
                },
                "features": {
                    "ring_edge_recall": round(feat.ring_edge_recall, 3),
                    "core_edge_density": round(feat.core_edge_density, 3),
                    "core50_edge_density": round(feat.core50_edge_density, 3),
                    "core_grad_mean": round(feat.core_grad_mean, 2),
                    "cad_grad_mean": round(feat.cad_grad_mean, 2),
                    "core_std": round(feat.core_std, 2),
                    "local_contrast": round(feat.local_contrast, 2),
                    "grad_orientation_corr": round(feat.grad_orientation_corr, 3),
                    "ref_ncc": round(feat.ref_ncc, 3) if feat.ref_ncc is not None else None,
                    "ref_ssim": round(feat.ref_ssim, 3) if feat.ref_ssim is not None else None,
                    "ref_grad_ratio": round(feat.ref_grad_ratio, 3) if feat.ref_grad_ratio is not None else None,
                },
            }
        )

    # Stage G: Inspection Visualization & Crops
    _emit("annotating", 88)
    out_dir = Path(output_dir)
    artifact_files = render_annotated_outputs(cad_bgr, real_bgr, component_results, out_dir)

    # Stage H: Summary Counts & Overall Decision
    _emit("finalizing", 96)
    overall_decision, decision_summary = compute_overall_decision(decisions_list, reg)
    summary_counts = {
        "total_components": len(component_results),
        "visible_components": sum(1 for c in component_results if c["visibility_status"] == "VISIBLE"),
        "not_visible_components": sum(1 for c in component_results if c["presence_status"] == "NOT_VISIBLE"),
        "present_count": sum(1 for c in component_results if c["presence_status"] == "PRESENT"),
        "absent_count": sum(1 for c in component_results if c["presence_status"] == "ABSENT"),
        "uncertain_count": sum(1 for c in component_results if c["presence_status"] == "UNCERTAIN"),
        "anomaly_count": sum(1 for c in component_results if c["presence_status"] == "PRESENT" and c["anomalies"]),
    }

    duration_ms = int(round((time.perf_counter() - t0) * 1000))
    _emit("completed", 100)

    return {
        "inspection_mode": active_mode,
        "overall_decision": overall_decision,
        "decision_summary": decision_summary,
        "duration_ms": duration_ms,
        "image_dimensions": {"width": real_bundle.width, "height": real_bundle.height},
        "mask_metadata": {
            "stencil_channel": parsed_mask.stencil_channel,
            "json_mask_key": parsed_mask.json_mask_key,
            "actual_mask_filename": parsed_mask.actual_mask_filename,
            "filename_mismatch_warning": parsed_mask.filename_mismatch_warning,
            "unique_stencils_found": len(parsed_mask.unique_stencils),
        },
        "registration": {
            "method": reg.method,
            "quality_score": round(reg.quality_score, 3),
            "edge_recall": round(reg.edge_recall, 3),
            "mean_edge_distance_px": round(reg.mean_edge_distance_px, 2),
            "max_corner_shift_px": round(reg.max_corner_shift_px, 2),
            "is_reliable": reg.is_reliable,
            "shift_x_px": round(float(reg.matrix_3x3[0, 2]), 2),
            "shift_y_px": round(float(reg.matrix_3x3[1, 2]), 2),
            "ref_inliers": reg.ref_inliers,
            "notes": reg.notes,
        },
        "summary": summary_counts,
        "artifacts": artifact_files,
        "components": component_results,
    }
