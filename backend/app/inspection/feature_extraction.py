"""Component-level multi-cue visual and structural feature extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import cv2
import numpy as np

from app.inspection.component_extraction import ExtractedComponent
from app.inspection.preprocessing import PreparedImageBundle


@dataclass
class ComponentFeatures:
    """Explainable visual, edge, gradient, and reference-comparison metrics."""

    projected_bbox: Tuple[int, int, int, int]
    projected_centroid: Tuple[float, float]
    ring_edge_recall: float
    core_edge_density: float
    core50_edge_density: float
    core_grad_mean: float
    cad_grad_mean: float
    core_std: float
    core50_std: float
    dynamic_range: float
    local_contrast: float
    grad_orientation_corr: float
    evidence_score: float
    # Reference-assisted metrics (None when running in CAD-to-Real mode)
    ref_ncc: float | None = None
    ref_ssim: float | None = None
    ref_grad_ratio: float | None = None
    ref_edge_preservation: float | None = None
    # Contours projected into real image
    projected_contours: list | None = None


def _compute_ssim_patch(img_a: np.ndarray, img_b: np.ndarray) -> float:
    """Fast Wang-Bovik structural similarity (SSIM) on two equal-sized grayscale patches."""
    if img_a.size < 64 or img_a.shape != img_b.shape:
        return 0.0
    a = img_a.astype(np.float32)
    b = img_b.astype(np.float32)
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    k = (7, 7)
    mu1 = cv2.GaussianBlur(a, k, 1.5)
    mu2 = cv2.GaussianBlur(b, k, 1.5)
    sigma1_sq = cv2.GaussianBlur(a * a, k, 1.5) - mu1 * mu1
    sigma2_sq = cv2.GaussianBlur(b * b, k, 1.5) - mu2 * mu2
    sigma12 = cv2.GaussianBlur(a * b, k, 1.5) - mu1 * mu2
    num = (2 * mu1 * mu2 + c1) * (2 * sigma12 + c2)
    den = (mu1 * mu1 + mu2 * mu2 + c1) * (sigma1_sq + sigma2_sq + c2) + 1e-6
    return float(np.clip((num / den).mean(), -1.0, 1.0))


def _orientation_histogram_corr(
    cad_gray: np.ndarray,
    real_gray: np.ndarray,
    mask: np.ndarray,
) -> float:
    """Compare 18-bin gradient orientation histogram inside a mask region."""
    ys, xs = np.where(mask > 0)
    if len(xs) < 40:
        return 0.0
    x1, y1, x2, y2 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(cad_gray.shape[1], xs.max() + 4), min(cad_gray.shape[0], ys.max() + 4)
    m_roi = mask[y1:y2, x1:x2] > 0

    def hist(g: np.ndarray) -> np.ndarray:
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
        mag = cv2.magnitude(gx, gy)
        ang = cv2.phase(gx, gy, angleInDegrees=True) % 180.0
        h, _ = np.histogram(ang[m_roi], bins=18, range=(0.0, 180.0), weights=mag[m_roi])
        s = h.sum()
        return h / s if s > 1e-6 else h

    h1 = hist(cad_gray[y1:y2, x1:x2])
    h2 = hist(real_gray[y1:y2, x1:x2])
    if h1.std() < 1e-6 or h2.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(h1, h2)[0, 1])


def extract_component_features(
    comp: ExtractedComponent,
    cad: PreparedImageBundle,
    real: PreparedImageBundle,
    warp_3x3: np.ndarray,
    real_edges_dil: np.ndarray,
    reference: PreparedImageBundle | None = None,
) -> ComponentFeatures:
    """Compute CAD-to-Real and optional Reference-Assisted features for one visible component."""
    assert comp.binary_mask is not None and comp.bbox is not None and comp.centroid is not None
    h, w = real.height, real.width

    # Warp component mask into real image coordinates
    m_real = cv2.warpPerspective(comp.binary_mask, warp_3x3, (w, h), flags=cv2.INTER_NEAREST)
    if m_real.sum() == 0:
        bx, by, bw, bh = comp.bbox
        return ComponentFeatures(
            projected_bbox=(bx, by, bw, bh),
            projected_centroid=comp.centroid,
            ring_edge_recall=0.0,
            core_edge_density=0.0,
            core50_edge_density=0.0,
            core_grad_mean=0.0,
            cad_grad_mean=0.0,
            core_std=0.0,
            core50_std=0.0,
            dynamic_range=0.0,
            local_contrast=0.0,
            grad_orientation_corr=0.0,
            evidence_score=0.0,
            projected_contours=[],
        )

    ys, xs = np.where(m_real > 0)
    x1, y1, x2, y2 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    proj_bbox = (x1, y1, x2 - x1 + 1, y2 - y1 + 1)
    proj_centroid = (float(xs.mean()), float(ys.mean()))

    # Extract projected simplified contours for frontend SVG rendering
    cnts, _ = cv2.findContours(m_real, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    proj_contours = []
    for cnt in cnts:
        if cv2.contourArea(cnt) < 30:
            continue
        eps = max(1.5, 0.004 * cv2.arcLength(cnt, True))
        approx = cv2.approxPolyDP(cnt, eps, True)
        pts = [[int(pt[0][0]), int(pt[0][1])] for pt in approx]
        if len(pts) >= 3:
            proj_contours.append(pts)

    # Distance transform on projected mask for interior cores (30% and 45%)
    dt = cv2.distanceTransform(m_real, cv2.DIST_L2, 3)
    max_r = float(dt.max())
    core = (dt >= max(2.0, 0.25 * max_r)).astype(np.uint8)
    core50 = (dt >= max(2.0, 0.45 * max_r)).astype(np.uint8)
    if core.sum() < 20:
        core = m_real
    if core50.sum() < 15:
        core50 = core

    # Boundary ring & outer surrounding background ring
    ring = cv2.dilate(m_real, np.ones((11, 11), np.uint8)) - cv2.erode(m_real, np.ones((7, 7), np.uint8))
    outer = cv2.dilate(m_real, np.ones((35, 35), np.uint8)) - cv2.dilate(m_real, np.ones((9, 9), np.uint8))

    # Work inside tight padded ROI for speed on 12MP images
    pad = 24
    rx1, ry1 = max(0, x1 - pad), max(0, y1 - pad)
    rx2, ry2 = min(w, x2 + pad + 1), min(h, y2 + pad + 1)

    cad_edges_roi = cv2.warpPerspective(
        cad.edges, warp_3x3, (w, h), flags=cv2.INTER_NEAREST
    )[ry1:ry2, rx1:rx2]
    cad_grad_roi = cv2.warpPerspective(
        cad.grad_mag, warp_3x3, (w, h), flags=cv2.INTER_LINEAR
    )[ry1:ry2, rx1:rx2]
    cad_gray_roi = cv2.warpPerspective(
        cad.clahe_gray, warp_3x3, (w, h), flags=cv2.INTER_LINEAR
    )[ry1:ry2, rx1:rx2]

    m_roi = m_real[ry1:ry2, rx1:rx2] > 0
    core_roi = core[ry1:ry2, rx1:rx2] > 0
    core50_roi = core50[ry1:ry2, rx1:rx2] > 0
    ring_roi = ring[ry1:ry2, rx1:rx2] > 0
    outer_roi = outer[ry1:ry2, rx1:rx2] > 0

    real_edges_roi = real.edges[ry1:ry2, rx1:rx2] > 0
    real_edges_dil_roi = real_edges_dil[ry1:ry2, rx1:rx2] > 0
    real_grad_roi = real.grad_mag[ry1:ry2, rx1:rx2]
    real_gray_roi = real.gray[ry1:ry2, rx1:rx2]
    real_clahe_roi = real.clahe_gray[ry1:ry2, rx1:rx2]

    # 1. CAD boundary ring edge recall
    cad_ring_e = (cad_edges_roi > 0) & ring_roi
    cad_ring_cnt = int(cad_ring_e.sum())
    if cad_ring_cnt > 0:
        ring_edge_recall = float((cad_ring_e & real_edges_dil_roi).sum()) / float(cad_ring_cnt)
    else:
        ring_edge_recall = float((real_edges_roi & ring_roi).mean())

    # 2. Core edge densities (25% and 45% radial interior)
    core_edge_density = float(real_edges_roi[core_roi].mean()) if core_roi.any() else 0.0
    core50_edge_density = float(real_edges_roi[core50_roi].mean()) if core50_roi.any() else 0.0

    # 3. Core gradient energy (Real vs CAD)
    core_grad_mean = float(real_grad_roi[core_roi].mean()) if core_roi.any() else 0.0
    cad_grad_mean = float(cad_grad_roi[core_roi].mean()) if core_roi.any() else 0.0

    # 4. Intensity variance & dynamic range
    core_std = float(real_gray_roi[core_roi].std()) if core_roi.any() else 0.0
    core50_std = float(real_gray_roi[core50_roi].std()) if core50_roi.any() else 0.0
    vals_in = real_gray_roi[m_roi]
    dynamic_range = float(np.percentile(vals_in, 95) - np.percentile(vals_in, 5)) if vals_in.size > 10 else 0.0

    # 5. Local contrast against outer background ring
    mean_in = float(vals_in.mean()) if vals_in.size > 0 else 0.0
    mean_out = float(real_gray_roi[outer_roi].mean()) if outer_roi.any() else mean_in
    local_contrast = abs(mean_in - mean_out)

    # 6. Gradient orientation histogram similarity (CAD vs Real)
    grad_ori_corr = _orientation_histogram_corr(cad_gray_roi, real_clahe_roi, m_roi.astype(np.uint8))

    # 7. Optional Reference-Assisted comparisons (aligned Real Reference vs Test)
    ref_ncc = None
    ref_ssim = None
    ref_grad_ratio = None
    ref_edge_pres = None
    if reference is not None:
        ref_gray_roi = reference.gray[ry1:ry2, rx1:rx2]
        ref_clahe_roi = reference.clahe_gray[ry1:ry2, rx1:rx2]
        ref_edges_roi = reference.edges[ry1:ry2, rx1:rx2] > 0
        ref_grad_roi = reference.grad_mag[ry1:ry2, rx1:rx2]

        r_vals = ref_clahe_roi.astype(np.float32).flatten()
        t_vals = real_clahe_roi.astype(np.float32).flatten()
        if r_vals.std() > 1e-3 and t_vals.std() > 1e-3:
            ref_ncc = float(np.corrcoef(r_vals, t_vals)[0, 1])
        else:
            ref_ncc = 0.0
        ref_ssim = _compute_ssim_patch(ref_clahe_roi, real_clahe_roi)
        ref_g_mean = float(ref_grad_roi[core_roi].mean()) if core_roi.any() else 1.0
        ref_grad_ratio = core_grad_mean / max(1.0, ref_g_mean)
        ref_e_cnt = int((ref_edges_roi & m_roi).sum())
        if ref_e_cnt > 5:
            ref_edges_dil_local = cv2.dilate((real.edges[ry1:ry2, rx1:rx2]), np.ones((7, 7), np.uint8)) > 0
            ref_edge_pres = float(((ref_edges_roi & m_roi) & ref_edges_dil_local).sum()) / float(ref_e_cnt)
        else:
            ref_edge_pres = 1.0 if core_edge_density < 0.02 else 0.5

    # Compute uncalibrated composite similarity / evidence score [0, 1]
    if comp.component_category == "structural":
        evidence = float(np.clip(0.75 * ring_edge_recall + 0.25 * min(1.0, local_contrast / 25.0), 0.0, 1.0))
    else:
        edge_term = np.clip(ring_edge_recall / 0.70, 0.0, 1.0)
        core_e_term = np.clip(core50_edge_density / 0.12, 0.0, 1.0)
        grad_term = np.clip(core_grad_mean / 28.0, 0.0, 1.0)
        std_term = np.clip(core_std / 24.0, 0.0, 1.0)
        evidence = float(np.clip(0.35 * edge_term + 0.25 * core_e_term + 0.25 * grad_term + 0.15 * std_term, 0.0, 1.0))
        if ref_ncc is not None and ref_ssim is not None:
            ref_term = float(np.clip(0.5 * max(0.0, ref_ncc) + 0.5 * max(0.0, ref_ssim), 0.0, 1.0))
            evidence = float(np.clip(0.65 * evidence + 0.35 * ref_term, 0.0, 1.0))

    return ComponentFeatures(
        projected_bbox=proj_bbox,
        projected_centroid=proj_centroid,
        ring_edge_recall=ring_edge_recall,
        core_edge_density=core_edge_density,
        core50_edge_density=core50_edge_density,
        core_grad_mean=core_grad_mean,
        cad_grad_mean=cad_grad_mean,
        core_std=core_std,
        core50_std=core50_std,
        dynamic_range=dynamic_range,
        local_contrast=local_contrast,
        grad_orientation_corr=grad_ori_corr,
        evidence_score=evidence,
        ref_ncc=ref_ncc,
        ref_ssim=ref_ssim,
        ref_grad_ratio=ref_grad_ratio,
        ref_edge_preservation=ref_edge_pres,
        projected_contours=proj_contours,
    )
