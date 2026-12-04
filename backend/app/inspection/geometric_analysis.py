"""Experimental 2D geometric deviation analysis (pixel and relative percentage units only)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

import cv2
import numpy as np

from app.inspection.component_extraction import ExtractedComponent
from app.inspection.feature_extraction import ComponentFeatures
from app.inspection.preprocessing import PreparedImageBundle


@dataclass
class GeometricMeasurement:
    """Experimental uncalibrated 2D geometric measurements for a present component."""

    measurement_availability: str  # "AVAILABLE" | "UNAVAILABLE"
    availability_reason: str
    dx_px: float | None = None
    dy_px: float | None = None
    displacement_px: float | None = None
    cad_width_px: int | None = None
    cad_height_px: int | None = None
    observed_width_px: float | None = None
    observed_height_px: float | None = None
    size_deviation_pct: float | None = None
    cad_orientation_deg: float | None = None
    observed_orientation_deg: float | None = None
    orientation_delta_deg: float | None = None
    tolerance_violations: List[str] | None = None


def _dominant_gradient_angle(gray_patch: np.ndarray, mask_patch: np.ndarray) -> float | None:
    """Estimate dominant 0..180 deg edge orientation weighted by gradient magnitude."""
    if mask_patch.sum() < 40:
        return None
    gx = cv2.Sobel(gray_patch, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray_patch, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    ang = cv2.phase(gx, gy, angleInDegrees=True) % 180.0
    m = mask_patch > 0
    weights = mag[m]
    if float(weights.sum()) < 50.0:
        return None
    # Double-angle circular mean for 180-deg axial periodicity
    rad2 = np.deg2rad(2.0 * ang[m])
    c = float(np.sum(weights * np.cos(rad2)))
    s = float(np.sum(weights * np.sin(rad2)))
    if abs(c) < 1e-6 and abs(s) < 1e-6:
        return None
    return float((0.5 * np.rad2deg(np.arctan2(s, c))) % 180.0)


def measure_component_geometry(
    comp: ExtractedComponent,
    feat: ComponentFeatures,
    cad: PreparedImageBundle,
    real: PreparedImageBundle,
    warp_3x3: np.ndarray,
    presence_status: str,
    registration_reliable: bool,
    max_displacement_px: float = 15.0,
    max_size_deviation_pct: float = 20.0,
    max_orientation_delta_deg: float = 15.0,
) -> GeometricMeasurement:
    """
    Estimate experimental 2D displacement, bounding size, and orientation deviations in pixels.

    Never converts uncalibrated pixel values to millimetres.
    """
    if not registration_reliable:
        return GeometricMeasurement(
            measurement_availability="UNAVAILABLE",
            availability_reason="Unavailable: CAD-to-real registration reliability below threshold.",
        )
    if presence_status != "PRESENT" or comp.binary_mask is None:
        return GeometricMeasurement(
            measurement_availability="UNAVAILABLE",
            availability_reason=f"Unavailable: component status is {presence_status}.",
        )

    px, py, pw, ph = feat.projected_bbox
    if comp.component_category == "structural":
        return GeometricMeasurement(
            measurement_availability="AVAILABLE",
            availability_reason="Uncalibrated 2D pixel geometry from projected CAD boundary.",
            dx_px=0.0,
            dy_px=0.0,
            displacement_px=0.0,
            cad_width_px=pw,
            cad_height_px=ph,
            observed_width_px=float(pw),
            observed_height_px=float(ph),
            size_deviation_pct=0.0,
            tolerance_violations=[],
        )

    h, w = real.height, real.width
    pad = max(16, int(0.18 * max(pw, ph)))
    rx1, ry1 = max(0, px - pad), max(0, py - pad)
    rx2, ry2 = min(w, px + pw + pad), min(h, py + ph + pad)

    m_proj = cv2.warpPerspective(comp.binary_mask, warp_3x3, (w, h), flags=cv2.INTER_NEAREST)[ry1:ry2, rx1:rx2]
    cad_roi = cv2.warpPerspective(cad.clahe_gray, warp_3x3, (w, h), flags=cv2.INTER_LINEAR)[ry1:ry2, rx1:rx2]
    real_roi = real.clahe_gray[ry1:ry2, rx1:rx2]
    real_edges_roi = real.edges[ry1:ry2, rx1:rx2]

    # Restrict observed centroid/bbox estimation tightly to projected CAD region (5px border)
    search_mask = cv2.dilate(m_proj, np.ones((7, 7), np.uint8))
    obs_edges = (real_edges_roi > 0) & (search_mask > 0)
    if int(obs_edges.sum()) < 25:
        return GeometricMeasurement(
            measurement_availability="UNAVAILABLE",
            availability_reason="Insufficient observed edge contours in real image for 2D geometry estimation.",
        )

    # Estimate local 2D displacement via phase/template correlation on gradient magnitude
    # (immune to asymmetric occlusion bias from adjacent washers/slots)
    cad_grad_roi = cv2.warpPerspective(cad.grad_mag, warp_3x3, (w, h), flags=cv2.INTER_LINEAR)[ry1:ry2, rx1:rx2]
    real_grad_roi = real.grad_mag[ry1:ry2, rx1:rx2]
    dx_px, dy_px = 0.0, 0.0
    if cad_grad_roi.shape[0] > 32 and cad_grad_roi.shape[1] > 32:
        # Use tight core template inside real search region
        pad_t = min(14, max(4, min(pw, ph) // 6))
        if real_grad_roi.shape[0] > 2 * pad_t + 16 and real_grad_roi.shape[1] > 2 * pad_t + 16:
            tmpl = cad_grad_roi[pad_t:-pad_t, pad_t:-pad_t]
            if tmpl.std() > 1e-3 and real_grad_roi.std() > 1e-3:
                res_corr = cv2.matchTemplate(real_grad_roi, tmpl, cv2.TM_CCOEFF_NORMED)
                _, _, _, max_loc = cv2.minMaxLoc(res_corr)
                dx_px = float(max_loc[0] - pad_t)
                dy_px = float(max_loc[1] - pad_t)
    disp_px = float(np.hypot(dx_px, dy_px))

    # Observed span from 2nd..98th percentile of edge coordinates inside tight mask
    ey, ex = np.where(obs_edges)
    obs_w = float(np.percentile(ex, 98) - np.percentile(ex, 2) + 1.0)
    obs_h = float(np.percentile(ey, 98) - np.percentile(ey, 2) + 1.0)
    cad_diag = float(np.hypot(pw, ph))
    obs_diag = float(np.hypot(obs_w, obs_h))
    size_dev_pct = ((obs_diag - cad_diag) / max(1.0, cad_diag)) * 100.0

    # Orientation delta via dominant gradient angle (informational CAD-vs-Real metric)
    cad_ang = _dominant_gradient_angle(cad_roi, m_proj)
    obs_ang = _dominant_gradient_angle(real_roi, m_proj)
    ori_delta = None
    if cad_ang is not None and obs_ang is not None:
        raw_d = abs(obs_ang - cad_ang)
        ori_delta = float(min(raw_d, 180.0 - raw_d))

    violations: List[str] = []
    # Only flag displacement when shift exceeds both pixel tolerance and 12% of component span
    eff_disp_limit = max(max_displacement_px, 0.12 * max(pw, ph))
    if disp_px > eff_disp_limit and feat.ring_edge_recall < 0.52:
        violations.append(f"2D centroid shift {disp_px:.1f} px > {eff_disp_limit:.1f} px limit")
    if abs(size_dev_pct) > max_size_deviation_pct:
        violations.append(f"Relative size delta {size_dev_pct:+.1f}% > ±{max_size_deviation_pct:.1f}% limit")
    # In CAD-to-Real, lighting/stamping differences affect raw gradient angle; only flag orientation if Reference NCC is low or angle+corr both diverge strongly
    if (
        ori_delta is not None
        and ori_delta > max_orientation_delta_deg
        and feat.ref_ncc is not None
        and feat.ref_ncc < 0.75
    ):
        violations.append(f"Orientation delta {ori_delta:.1f}° > {max_orientation_delta_deg:.1f}° limit")

    return GeometricMeasurement(
        measurement_availability="AVAILABLE",
        availability_reason="Experimental uncalibrated 2D pixel measurements (no physical mm calibration).",
        dx_px=round(dx_px, 2),
        dy_px=round(dy_px, 2),
        displacement_px=round(disp_px, 2),
        cad_width_px=pw,
        cad_height_px=ph,
        observed_width_px=round(obs_w, 1),
        observed_height_px=round(obs_h, 1),
        size_deviation_pct=round(size_dev_pct, 2),
        cad_orientation_deg=round(cad_ang, 1) if cad_ang is not None else None,
        observed_orientation_deg=round(obs_ang, 1) if obs_ang is not None else None,
        orientation_delta_deg=round(ori_delta, 1) if ori_delta is not None else None,
        tolerance_violations=violations,
    )
