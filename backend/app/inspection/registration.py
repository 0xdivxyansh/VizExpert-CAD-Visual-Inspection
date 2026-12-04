"""CAD-to-Real and Test-to-Reference image registration with quality verification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from app.inspection.preprocessing import PreparedImageBundle


@dataclass
class RegistrationResult:
    """Geometric transformation and quality diagnostics for CAD-to-Real alignment."""

    matrix_3x3: np.ndarray
    method: str
    quality_score: float
    edge_recall: float
    mean_edge_distance_px: float
    max_corner_shift_px: float
    is_reliable: bool
    notes: str
    ref_to_test_matrix: np.ndarray | None = None
    ref_inliers: int = 0


def _compute_chamfer_score(
    fg_edge_pts_x: np.ndarray,
    fg_edge_pts_y: np.ndarray,
    real_dist_map: np.ndarray,
    dx: float,
    dy: float,
    w: int,
    h: int,
) -> float:
    nx = np.round(fg_edge_pts_x + dx).astype(np.int32)
    ny = np.round(fg_edge_pts_y + dy).astype(np.int32)
    valid = (nx >= 0) & (nx < w) & (ny >= 0) & (ny < h)
    if valid.sum() < 20:
        return 1e6
    return float(real_dist_map[ny[valid], nx[valid]].mean())


def register_cad_to_real(
    cad: PreparedImageBundle,
    real: PreparedImageBundle,
    stencil_map: np.ndarray,
    quality_threshold: float = 0.35,
    manual_anchors: Optional[List[Tuple[Tuple[float, float], Tuple[float, float]]]] = None,
) -> RegistrationResult:
    """
    Register the CAD render onto the real photograph.

    Uses foreground-masked structural edge chamfer alignment (plus optional manual anchors
    or SIFT/ORB fallback for larger viewpoint shifts) so cluttered real backgrounds and
    photometric CAD-vs-Real differences do not corrupt alignment.
    """
    h, w = cad.height, cad.width

    # Optional manual anchor override (>= 3 affine or >= 4 homography pairs)
    if manual_anchors and len(manual_anchors) >= 3:
        src = np.float32([p[0] for p in manual_anchors])
        dst = np.float32([p[1] for p in manual_anchors])
        if len(manual_anchors) >= 4:
            H, _ = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
            if H is not None:
                M3 = H.astype(np.float64)
                method = f"MANUAL_HOMOGRAPHY ({len(manual_anchors)} pts)"
            else:
                M2, _ = cv2.estimateAffinePartial2D(src, dst)
                M3 = np.vstack([M2, [0, 0, 1]])
                method = f"MANUAL_AFFINE ({len(manual_anchors)} pts)"
        else:
            M2 = cv2.getAffineTransform(src[:3], dst[:3])
            M3 = np.vstack([M2, [0, 0, 1]])
            method = f"MANUAL_AFFINE (3 pts)"

        score, edge_recall, mean_dist, max_shift = _evaluate_alignment(cad, real, stencil_map, M3)
        return RegistrationResult(
            matrix_3x3=M3,
            method=method,
            quality_score=score,
            edge_recall=edge_recall,
            mean_edge_distance_px=mean_dist,
            max_corner_shift_px=max_shift,
            is_reliable=score >= quality_threshold,
            notes="Aligned via user-supplied anchor points.",
        )

    # Build clean geometric CAD boundary edges: combine stencil silhouette boundaries with
    # smoothed CAD edges so procedural CAD paint texture does not dilute registration quality.
    fg_bin = (stencil_map > 0).astype(np.uint8)
    nl, lbl, st, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
    struct_mask = np.zeros_like(fg_bin)
    for i in range(1, nl):
        if st[i, cv2.CC_STAT_AREA] >= 50000:
            struct_mask[lbl == i] = 1
    if struct_mask.sum() < 10000:
        struct_mask = fg_bin

    # Clean structural edges: outer silhouette + internal component boundaries + smoothed strong CAD edges
    struct_grad = cv2.morphologyEx(struct_mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    cad_smooth = cv2.GaussianBlur(cad.clahe_gray, (7, 7), 1.5)
    cad_struct_edges = cv2.Canny(cad_smooth, 55, 150) > 0
    anchor_roi = cv2.dilate(struct_mask, np.ones((9, 9), np.uint8)) > 0
    fg_edges_in = (struct_grad | cad_struct_edges) & anchor_roi
    ys, xs = np.where(fg_edges_in)

    if len(xs) < 50:
        M3 = np.eye(3, dtype=np.float64)
        return RegistrationResult(
            matrix_3x3=M3,
            method="FAILED_NO_CAD_EDGES",
            quality_score=0.0,
            edge_recall=0.0,
            mean_edge_distance_px=999.0,
            max_corner_shift_px=0.0,
            is_reliable=False,
            notes="Insufficient structural CAD edges inside foreground mask.",
        )

    # Subsample CAD edge points deterministically for fast coarse-to-fine chamfer search
    step = max(1, len(xs) // 4500)
    pts_x = xs[::step].astype(np.float32)
    pts_y = ys[::step].astype(np.float32)

    # Downscaled distance transform for fast wide search (+/- 8% of image size)
    scale = 0.25
    sw, sh = int(w * scale), int(h * scale)
    real_edges_s = cv2.resize(real.edges, (sw, sh), interpolation=cv2.INTER_NEAREST)
    real_dt_s = cv2.distanceTransform((255 - real_edges_s).astype(np.uint8), cv2.DIST_L2, 3)

    s_pts_x = pts_x * scale
    s_pts_y = pts_y * scale
    search_r = max(8, int(0.05 * sw))
    best_s = (1e9, 0, 0)
    for dx in range(-search_r, search_r + 1, 2):
        for dy in range(-search_r, search_r + 1, 2):
            val = _compute_chamfer_score(s_pts_x, s_pts_y, real_dt_s, dx, dy, sw, sh)
            if val < best_s[0]:
                best_s = (val, dx, dy)

    # Full-resolution fine chamfer refinement around best coarse translation
    real_dt_full = cv2.distanceTransform((255 - real.edges).astype(np.uint8), cv2.DIST_L2, 3)
    cx = int(round(best_s[1] / scale))
    cy = int(round(best_s[2] / scale))
    best_full = (1e9, cx, cy)
    for dx in range(cx - 8, cx + 9, 2):
        for dy in range(cy - 8, cy + 9, 2):
            val = _compute_chamfer_score(pts_x, pts_y, real_dt_full, dx, dy, w, h)
            if val < best_full[0]:
                best_full = (val, dx, dy)

    fx, fy = best_full[1], best_full[2]
    for dx in range(fx - 2, fx + 3):
        for dy in range(fy - 2, fy + 3):
            val = _compute_chamfer_score(pts_x, pts_y, real_dt_full, dx, dy, w, h)
            if val < best_full[0]:
                best_full = (val, dx, dy)

    M_chamfer = np.array([[1.0, 0.0, float(best_full[1])], [0.0, 1.0, float(best_full[2])], [0.0, 0.0, 1.0]], dtype=np.float64)
    chamfer_score, chamfer_recall, chamfer_dist, chamfer_shift = _evaluate_alignment(
        cad, real, stencil_map, M_chamfer, real_dt_full
    )

    # Optional ECC translation refinement on blurred gradient magnitude masked strictly inside foreground
    M_best = M_chamfer
    best_score, best_recall, best_dist, best_shift = chamfer_score, chamfer_recall, chamfer_dist, chamfer_shift
    method = "STRUCTURAL_CHAMFER_TRANSLATION"

    # Also test identity if shift is very small
    id_score, id_recall, id_dist, id_shift = _evaluate_alignment(
        cad, real, stencil_map, np.eye(3, dtype=np.float64), real_dt_full
    )
    if id_score > best_score + 0.01:
        M_best = np.eye(3, dtype=np.float64)
        best_score, best_recall, best_dist, best_shift = id_score, id_recall, id_dist, id_shift
        method = "IDENTITY_VERIFIED"

    # Try masked SIFT+RANSAC if chamfer quality is weak (e.g. larger rotation/scale/perspective shift)
    if best_score < max(0.45, quality_threshold):
        sift_M = _try_masked_sift_homography(cad.clahe_gray, real.clahe_gray, anchor_roi.astype(np.uint8) * 255)
        if sift_M is not None:
            s_score, s_recall, s_dist, s_shift = _evaluate_alignment(cad, real, stencil_map, sift_M, real_dt_full)
            if s_score > best_score + 0.05 and s_shift < 0.35 * max(w, h):
                M_best = sift_M
                best_score, best_recall, best_dist, best_shift = s_score, s_recall, s_dist, s_shift
                method = "MASKED_SIFT_HOMOGRAPHY"

    is_reliable = best_score >= quality_threshold and best_recall >= 0.25
    notes = (
        f"Structural edge chamfer alignment: shift=({M_best[0,2]:+.1f}, {M_best[1,2]:+.1f}) px, "
        f"edge recall={best_recall:.2f}, mean distance={best_dist:.2f} px."
    )
    if not is_reliable:
        notes += " Registration quality below reliability threshold; visible components will be marked UNCERTAIN."

    return RegistrationResult(
        matrix_3x3=M_best,
        method=method,
        quality_score=float(best_score),
        edge_recall=float(best_recall),
        mean_edge_distance_px=float(best_dist),
        max_corner_shift_px=float(best_shift),
        is_reliable=is_reliable,
        notes=notes,
    )


def _evaluate_alignment(
    cad: PreparedImageBundle,
    real: PreparedImageBundle,
    stencil_map: np.ndarray,
    M3: np.ndarray,
    real_dt: np.ndarray | None = None,
) -> Tuple[float, float, float, float]:
    h, w = cad.height, cad.width
    if real_dt is None:
        real_dt = cv2.distanceTransform((255 - real.edges).astype(np.uint8), cv2.DIST_L2, 3)

    fg_bin = (stencil_map > 0).astype(np.uint8)
    struct_grad = cv2.morphologyEx(fg_bin, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    cad_smooth = cv2.GaussianBlur(cad.clahe_gray, (7, 7), 1.5)
    cad_clean_edges = cv2.bitwise_or(struct_grad * 255, cv2.Canny(cad_smooth, 55, 150))
    fg_roi = cv2.dilate(fg_bin, np.ones((7, 7), np.uint8))
    fg_edges_w = cv2.warpPerspective(cad_clean_edges, M3, (w, h), flags=cv2.INTER_NEAREST)
    fg_roi_w = cv2.warpPerspective(fg_roi, M3, (w, h), flags=cv2.INTER_NEAREST)

    active = (fg_edges_w > 0) & (fg_roi_w > 0)
    if active.sum() < 20:
        return 0.0, 0.0, 999.0, 0.0

    dists = real_dt[active]
    mean_dist = float(dists.mean())
    # Edge recall within 6 px tolerance
    edge_recall = float((dists <= 6.5).mean())

    # Combined normalized score in [0, 1]
    dist_score = float(np.exp(-mean_dist / 10.0))
    quality = 0.65 * edge_recall + 0.35 * dist_score

    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    tc = cv2.perspectiveTransform(corners, M3)
    max_shift = float(np.linalg.norm(tc - corners, axis=2).max())
    return quality, edge_recall, mean_dist, max_shift


def _try_masked_sift_homography(
    cad_gray: np.ndarray,
    real_gray: np.ndarray,
    fg_mask: np.ndarray,
) -> np.ndarray | None:
    try:
        sift = cv2.SIFT_create(nfeatures=2000)
        kp1, des1 = sift.detectAndCompute(cad_gray, fg_mask)
        kp2, des2 = sift.detectAndCompute(real_gray, None)
        if des1 is None or des2 is None or len(kp1) < 10 or len(kp2) < 10:
            return None
        bf = cv2.BFMatcher()
        matches = bf.knnMatch(des1, des2, k=2)
        good = [m for m, n in matches if m.distance < 0.75 * n.distance]
        if len(good) < 12:
            return None
        src_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        H, inliers = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
        if H is None or inliers is None or int(inliers.sum()) < 10:
            return None
        # Reject degenerate homographies via determinant bounds
        det = float(np.linalg.det(H[:2, :2]))
        if det < 0.5 or det > 2.0:
            return None
        return H.astype(np.float64)
    except Exception:
        return None


def register_test_to_reference(
    ref: PreparedImageBundle,
    test: PreparedImageBundle,
) -> Tuple[np.ndarray, int]:
    """Align a test photograph onto a verified real reference photograph via SIFT + RANSAC."""
    try:
        sift = cv2.SIFT_create(nfeatures=2500)
        kp1, des1 = sift.detectAndCompute(ref.clahe_gray, None)
        kp2, des2 = sift.detectAndCompute(test.clahe_gray, None)
        if des1 is not None and des2 is not None and len(kp1) >= 10 and len(kp2) >= 10:
            bf = cv2.BFMatcher()
            matches = bf.knnMatch(des1, des2, k=2)
            good = [m for m, n in matches if m.distance < 0.72 * n.distance]
            if len(good) >= 12:
                src_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                H, inliers = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 3.0)
                if H is not None and inliers is not None and int(inliers.sum()) >= 12:
                    det = float(np.linalg.det(H[:2, :2]))
                    if 0.6 <= det <= 1.6:
                        return H.astype(np.float64), int(inliers.sum())
    except Exception:
        pass
    return np.eye(3, dtype=np.float64), 0
