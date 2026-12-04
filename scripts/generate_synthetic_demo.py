"""Generate a lightweight, non-proprietary synthetic demonstration dataset for VizExpert."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "synthetic_demo"


def _hex_points(cx: int, cy: int, radius: int, angle_deg: float = 0.0) -> np.ndarray:
    angles = np.deg2rad(np.arange(0, 360, 60) + angle_deg)
    pts = np.stack([cx + radius * np.cos(angles), cy + radius * np.sin(angles)], axis=1)
    return np.round(pts).astype(np.int32)


def generate() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    w, h = 1280, 960

    # CAD render (FG_00.png) on dark background
    cad = np.zeros((h, w, 3), dtype=np.uint8)
    bx1, by1, bx2, by2 = 240, 150, 1040, 810
    cv2.rectangle(cad, (bx1, by1), (bx2, by2), (138, 102, 58), -1)
    cv2.rectangle(cad, (bx1, by1), (bx2, by2), (185, 152, 108), 4)
    # Center inspection cutout window
    cv2.rectangle(cad, (530, 390), (750, 570), (20, 20, 20), -1)
    cv2.rectangle(cad, (530, 390), (750, 570), (165, 130, 85), 3)

    # Stencil mask (Red channel holds StencilValue 1..9)
    stencil = np.zeros((h, w), dtype=np.uint8)
    stencil[by1:by2, bx1:bx2] = 1
    stencil[390:570, 530:750] = 0

    corners = [
        ("tl", 360, 270, 2, 6),
        ("tr", 920, 270, 3, 7),
        ("bl", 360, 690, 4, 8),
        ("br", 920, 690, 5, 9),
    ]

    for _, cx, cy, bolt_sv, wash_sv in corners:
        cv2.circle(cad, (cx, cy), 68, (88, 92, 98), -1)
        cv2.circle(cad, (cx, cy), 68, (145, 150, 156), 2)
        hex_pts = _hex_points(cx, cy, 46, 15.0)
        cv2.fillPoly(cad, [hex_pts], (185, 190, 196))
        cv2.polylines(cad, [hex_pts], True, (75, 80, 86), 3)
        cv2.circle(cad, (cx, cy), 22, (150, 155, 160), 2)

        cv2.circle(stencil, (cx, cy), 68, wash_sv, -1)
        cv2.fillPoly(stencil, [hex_pts], bolt_sv)

    mask_bgr = np.zeros((h, w, 3), dtype=np.uint8)
    mask_bgr[:, :, 2] = stencil

    def make_real(missing_tr: bool) -> np.ndarray:
        rng = np.random.default_rng(123 if not missing_tr else 456)
        # Neutral industrial workbench background with subtle grain
        bg = np.full((h, w, 3), 205, dtype=np.uint8)
        noise = rng.integers(-8, 9, size=(h, w, 1), dtype=np.int16)
        bg = np.clip(bg.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # Slight camera shift (+4, -3) px
        sx, sy = 4, -3
        # Brushed aluminum plate
        cv2.rectangle(bg, (bx1 + sx, by1 + sy), (bx2 + sx, by2 + sy), (132, 136, 140), -1)
        cv2.rectangle(bg, (bx1 + sx, by1 + sy), (bx2 + sx, by2 + sy), (70, 74, 78), 4)
        cv2.rectangle(bg, (530 + sx, 390 + sy), (750 + sx, 570 + sy), (188, 190, 192), -1)
        cv2.rectangle(bg, (530 + sx, 390 + sy), (750 + sx, 570 + sy), (82, 86, 90), 3)

        for tag, cx, cy, _, _ in corners:
            px, py = cx + sx, cy + sy
            if missing_tr and tag == "tr":
                # Subtle M8 clearance hole (smaller than hex bolt head)
                cv2.circle(bg, (px, py), 15, (120, 124, 128), -1)
                cv2.circle(bg, (px, py), 15, (105, 108, 112), 1)
                continue
            # Washer + 3D shaded hex bolt head with inner stamp detail
            cv2.circle(bg, (px, py), 68, (158, 162, 166), -1)
            cv2.circle(bg, (px, py), 68, (78, 82, 86), 2)
            hex_pts = _hex_points(px, py, 46, 15.0)
            cv2.fillPoly(bg, [hex_pts], (182, 186, 190))
            cv2.polylines(bg, [hex_pts], True, (60, 64, 68), 3)
            cv2.circle(bg, (px, py), 25, (218, 222, 226), 2)
            cv2.line(bg, (px - 14, py), (px + 14, py), (92, 96, 100), 2)
            cv2.line(bg, (px, py - 14), (px, py + 14), (92, 96, 100), 2)
        return bg

    components = [
        {"NodeId": 0, "Name": "bracket_plate", "StencilValue": 1},
        {"NodeId": 0, "Name": "hex_bolt_tl", "StencilValue": 2},
        {"NodeId": 0, "Name": "hex_bolt_tr", "StencilValue": 3},
        {"NodeId": 0, "Name": "hex_bolt_bl", "StencilValue": 4},
        {"NodeId": 0, "Name": "hex_bolt_br", "StencilValue": 5},
        {"NodeId": 0, "Name": "washer_tl", "StencilValue": 6},
        {"NodeId": 0, "Name": "washer_tr", "StencilValue": 7},
        {"NodeId": 0, "Name": "washer_bl", "StencilValue": 8},
        {"NodeId": 0, "Name": "washer_br", "StencilValue": 9},
        {"NodeId": 0, "Name": "rear_dowel_hidden", "StencilValue": 10},
    ]

    cv2.imwrite(str(OUT_DIR / "FG_00.png"), cad)
    cv2.imwrite(str(OUT_DIR / "Mask_00_00.png"), mask_bgr)
    cv2.imwrite(str(OUT_DIR / "BG_00.png"), make_real(missing_tr=False))
    cv2.imwrite(str(OUT_DIR / "BG_00_MissingTopRight.png"), make_real(missing_tr=True))
    (OUT_DIR / "0000.json").write_text(json.dumps({"Mask_00_00.png": components}, indent=2), encoding="utf-8")
    print("Generated synthetic demo dataset at", OUT_DIR)


if __name__ == "__main__":
    generate()
