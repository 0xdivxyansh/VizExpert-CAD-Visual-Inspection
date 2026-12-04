"""Non-destructive image loading and photometric preprocessing for CAD and real images."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np

from app.core.config import settings


class InputValidationError(ValueError):
    """Raised when an input image, mask, or JSON mapping fails validation."""


@dataclass
class PreparedImageBundle:
    """Original and auxiliary normalized representations without altering source data."""

    raw_bgr: np.ndarray
    gray: np.ndarray
    clahe_gray: np.ndarray
    edges: np.ndarray
    grad_mag: np.ndarray
    has_alpha: bool
    alpha_mask: np.ndarray | None
    width: int
    height: int


def load_color_image(path: str | Path, label: str = "image") -> Tuple[np.ndarray, bool, np.ndarray | None]:
    """Load an image in BGR order, preserving optional alpha separately."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise InputValidationError(f"Missing {label} file: {p.name}")

    img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    if img is None or img.size == 0:
        raise InputValidationError(f"Unable to decode {label} file '{p.name}'. Ensure it is a valid PNG/JPG/BMP image.")
    if img.shape[0] * img.shape[1] > settings.max_image_pixels:
        raise InputValidationError(
            f"{label} '{p.name}' ({img.shape[1]}x{img.shape[0]}) exceeds maximum allowed pixel budget "
            f"({settings.max_image_pixels:,} px)."
        )

    if img.ndim == 2:
        bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        return bgr, False, None

    if img.shape[2] == 4:
        alpha = img[:, :, 3].copy()
        bgr = img[:, :, :3].copy()
        return bgr, True, alpha

    if img.shape[2] == 3:
        return img.copy(), False, None

    raise InputValidationError(
        f"Unsupported channel count ({img.shape[2]}) for {label} '{p.name}'. Expected 1, 3, or 4 channels."
    )


def prepare_image_bundle(
    bgr: np.ndarray,
    has_alpha: bool = False,
    alpha_mask: np.ndarray | None = None,
    clahe_clip: float = 2.5,
) -> PreparedImageBundle:
    """Build grayscale, CLAHE-normalized, Canny edge, and Sobel gradient maps."""
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    # Light Gaussian smoothing preserves subtle washer rim edges while reducing sensor noise
    denoised = cv2.GaussianBlur(gray, (3, 3), 0.75)
    clahe = cv2.createCLAHE(clipLimit=clahe_clip, tileGridSize=(8, 8))
    clahe_gray = clahe.apply(denoised)

    edges = cv2.Canny(clahe_gray, threshold1=40, threshold2=120)

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = cv2.magnitude(gx, gy)

    return PreparedImageBundle(
        raw_bgr=bgr,
        gray=gray,
        clahe_gray=clahe_gray,
        edges=edges,
        grad_mag=grad_mag,
        has_alpha=has_alpha,
        alpha_mask=alpha_mask,
        width=w,
        height=h,
    )


def validate_same_resolution(
    shape_a: Tuple[int, int],
    shape_b: Tuple[int, int],
    label_a: str,
    label_b: str,
) -> None:
    """Validate that two visual inputs share compatible dimensions."""
    if shape_a != shape_b:
        raise InputValidationError(
            f"Resolution mismatch between {label_a} ({shape_a[1]}x{shape_a[0]}) "
            f"and {label_b} ({shape_b[1]}x{shape_b[0]})."
        )
