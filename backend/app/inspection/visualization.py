"""Generate annotated CAD/real inspection images and per-component inspection crops."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

# Industrial palette (BGR for OpenCV) matching VizExpert UI design system
COLOR_PRESENT = (61, 128, 21)     # #15803D Green
COLOR_ABSENT = (38, 38, 220)      # #DC2626 Red
COLOR_AMBER = (31, 121, 183)      # #B7791F Amber
COLOR_GRAY = (139, 116, 100)      # #64748B Slate gray


def _status_color(status: str, anomalies: List[str]) -> tuple[int, int, int]:
    if status == "ABSENT":
        return COLOR_ABSENT
    if status == "UNCERTAIN" or (status == "PRESENT" and anomalies):
        return COLOR_AMBER
    if status == "PRESENT":
        return COLOR_PRESENT
    return COLOR_GRAY


def render_annotated_outputs(
    cad_bgr: np.ndarray,
    real_bgr: np.ndarray,
    components_payload: List[Dict[str, Any]],
    output_dir: Path,
    max_display_width: int = 1600,
) -> Dict[str, str]:
    """
    Save original display images, annotated CAD/real images, and per-component crops.

    Returns relative filenames inside output_dir.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    crops_dir = output_dir / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)

    h, w = real_bgr.shape[:2]
    cad_h, cad_w = cad_bgr.shape[:2]
    scale = min(1.0, max_display_width / float(max(w, cad_w)))
    disp_w, disp_h = int(round(w * scale)), int(round(h * scale))
    cad_disp_w, cad_disp_h = int(round(cad_w * scale)), int(round(cad_h * scale))

    # Save display-ready originals (so frontend SVG overlays align in exact original coordinates)
    cv2.imwrite(str(output_dir / "cad_original.jpg"), cv2.resize(cad_bgr, (cad_disp_w, cad_disp_h)), [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(output_dir / "real_original.jpg"), cv2.resize(real_bgr, (disp_w, disp_h)), [cv2.IMWRITE_JPEG_QUALITY, 90])

    cad_ann = cad_bgr.copy()
    real_ann = real_bgr.copy()
    cad_overlay = cad_bgr.copy()
    real_overlay = real_bgr.copy()

    thickness = max(2, int(round(w / 700)))
    font_scale = max(0.55, w / 3400.0)

    for comp in components_payload:
        status = comp["presence_status"]
        if status == "NOT_VISIBLE":
            continue
        anomalies = comp.get("anomalies", [])
        color = _status_color(status, anomalies)
        sv = comp["stencil_value"]
        name = comp["name"]
        cat = comp.get("component_category", "hardware")

        # Semi-transparent fill for projected contours (skip huge structural body fill so image stays readable)
        if cat != "structural":
            for pts in comp.get("cad_contours", []):
                arr = np.array(pts, dtype=np.int32)
                cv2.fillPoly(cad_overlay, [arr], color)
                cv2.polylines(cad_ann, [arr], True, color, thickness)
            for pts in comp.get("real_contours", []):
                arr = np.array(pts, dtype=np.int32)
                cv2.fillPoly(real_overlay, [arr], color)
                cv2.polylines(real_ann, [arr], True, color, thickness)

        # Draw bounding boxes & labels
        cb = comp.get("cad_bbox")
        rb = comp.get("real_bbox")
        tag = f"#{sv} {name[:18]} [{status}]"
        if cb:
            x, y, bw, bh = cb
            line_w = 2 if cat == "structural" else thickness + 1
            cv2.rectangle(cad_ann, (x, y), (x + bw, y + bh), color, line_w)
            cv2.putText(cad_ann, tag, (x, max(28, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, color, 2)
        if rb:
            x, y, bw, bh = rb
            line_w = 2 if cat == "structural" else thickness + 1
            cv2.rectangle(real_ann, (x, y), (x + bw, y + bh), color, line_w)
            cv2.putText(real_ann, tag, (x, max(28, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, color, 2)

        # Save component-level CAD and Real inspection crops
        if cb and rb:
            cx, cy, cw, ch = cb
            rx, ry, rw, rh = rb
            cpad = max(20, int(0.2 * max(cw, ch)))
            rpad = max(20, int(0.2 * max(rw, rh)))
            c_crop = cad_bgr[max(0, cy - cpad) : min(cad_h, cy + ch + cpad), max(0, cx - cpad) : min(cad_w, cx + cw + cpad)]
            r_crop = real_bgr[max(0, ry - rpad) : min(h, ry + rh + rpad), max(0, rx - rpad) : min(w, rx + rw + rpad)]
            if c_crop.size > 0:
                cv2.imwrite(str(crops_dir / f"sv_{sv}_cad.jpg"), _fit_crop(c_crop, 240), [cv2.IMWRITE_JPEG_QUALITY, 88])
            if r_crop.size > 0:
                cv2.imwrite(str(crops_dir / f"sv_{sv}_real.jpg"), _fit_crop(r_crop, 240), [cv2.IMWRITE_JPEG_QUALITY, 88])

    cad_final = cv2.addWeighted(cad_ann, 0.78, cad_overlay, 0.22, 0)
    real_final = cv2.addWeighted(real_ann, 0.78, real_overlay, 0.22, 0)

    cv2.imwrite(str(output_dir / "cad_annotated.jpg"), cv2.resize(cad_final, (cad_disp_w, cad_disp_h)), [cv2.IMWRITE_JPEG_QUALITY, 90])
    cv2.imwrite(str(output_dir / "real_annotated.jpg"), cv2.resize(real_final, (disp_w, disp_h)), [cv2.IMWRITE_JPEG_QUALITY, 90])

    return {
        "cad_original": "cad_original.jpg",
        "real_original": "real_original.jpg",
        "cad_annotated": "cad_annotated.jpg",
        "real_annotated": "real_annotated.jpg",
    }


def _fit_crop(img: np.ndarray, max_dim: int = 240) -> np.ndarray:
    h, w = img.shape[:2]
    if max(h, w) <= max_dim:
        return img
    s = max_dim / float(max(h, w))
    return cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))))
