"""CAD stencil mask and JSON component mapping parser with channel verification."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

from app.inspection.preprocessing import InputValidationError


@dataclass
class ComponentSpec:
    """Component specification parsed from the CAD JSON mapping."""

    node_id: int
    name: str
    stencil_value: int


@dataclass
class ParsedMaskData:
    """Decoded 2D stencil array, component specs, and association metadata."""

    stencil_map: np.ndarray
    components: List[ComponentSpec]
    stencil_channel: str
    json_mask_key: str
    actual_mask_filename: str
    filename_mismatch_warning: str | None
    unique_stencils: List[int]
    width: int
    height: int


def parse_component_json(json_path: str | Path) -> tuple[str, List[ComponentSpec]]:
    """Parse component mapping JSON supporting both {mask_name: [...]} and {components: [...]}."""
    p = Path(json_path)
    if not p.exists() or not p.is_file():
        raise InputValidationError(f"Missing JSON mapping file: {p.name}")

    try:
        raw: Any = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InputValidationError(f"Invalid JSON syntax in '{p.name}': {exc.msg}") from exc

    mask_key = ""
    entries: Any = None
    if isinstance(raw, dict):
        if "components" in raw and isinstance(raw["components"], list):
            mask_key = str(raw.get("mask", ""))
            entries = raw["components"]
        else:
            list_keys = [k for k, v in raw.items() if isinstance(v, list)]
            if not list_keys:
                raise InputValidationError(
                    f"JSON '{p.name}' does not contain a component list mapped to a mask key."
                )
            mask_key = list_keys[0]
            entries = raw[mask_key]
    elif isinstance(raw, list):
        entries = raw
    else:
        raise InputValidationError(f"Unsupported JSON root type in '{p.name}'. Expected object or list.")

    if not entries:
        raise InputValidationError(f"JSON '{p.name}' contains zero component definitions.")

    specs: List[ComponentSpec] = []
    seen_stencils: set[int] = set()
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            raise InputValidationError(f"Component entry #{idx} in '{p.name}' must be an object.")
        if "Name" not in item or "StencilValue" not in item:
            raise InputValidationError(
                f"Component entry #{idx} in '{p.name}' is missing required 'Name' or 'StencilValue' fields."
            )
        try:
            sv = int(item["StencilValue"])
            node_id = int(item.get("NodeId", 0))
        except (TypeError, ValueError) as exc:
            raise InputValidationError(f"Invalid integer StencilValue/NodeId at entry #{idx} in '{p.name}'.") from exc

        if sv <= 0 or sv > 255:
            raise InputValidationError(f"StencilValue {sv} out of supported 8-bit stencil range [1, 255].")
        if sv in seen_stencils:
            raise InputValidationError(f"Duplicate StencilValue {sv} found in '{p.name}'.")
        seen_stencils.add(sv)
        specs.append(ComponentSpec(node_id=node_id, name=str(item["Name"]), stencil_value=sv))

    return mask_key, specs


def decode_stencil_mask(mask_path: str | Path, json_path: str | Path) -> ParsedMaskData:
    """
    Load CAD stencil mask preserving BGR channel encoding and associate with JSON components.

    Verifies which color channel holds integer StencilValues (never naively converting to grayscale).
    """
    mp = Path(mask_path)
    if not mp.exists() or not mp.is_file():
        raise InputValidationError(f"Missing CAD mask file: {mp.name}")

    mask_img = cv2.imread(str(mp), cv2.IMREAD_UNCHANGED)
    if mask_img is None or mask_img.size == 0:
        raise InputValidationError(f"Unable to decode mask file '{mp.name}'.")

    if mask_img.dtype != np.uint8:
        raise InputValidationError(
            f"Unsupported mask dtype '{mask_img.dtype}' in '{mp.name}'. Expected 8-bit uint8 stencil mask."
        )

    json_key, specs = parse_component_json(json_path)
    expected_stencils = {c.stencil_value for c in specs}

    if mask_img.ndim == 2:
        stencil_map = mask_img.copy()
        channel_name = "GRAY"
    elif mask_img.ndim == 3 and mask_img.shape[2] >= 3:
        # OpenCV reads BGR (0=B, 1=G, 2=R). Pick channel with maximum overlap with JSON StencilValues.
        ch_names = ["B", "G", "R", "A"][: mask_img.shape[2]]
        best_idx = -1
        best_overlap = -1
        for idx in range(min(3, mask_img.shape[2])):
            uniq = set(np.unique(mask_img[:, :, idx]).tolist())
            overlap = len(uniq & expected_stencils)
            if overlap > best_overlap:
                best_overlap = overlap
                best_idx = idx
        if best_overlap <= 0:
            raise InputValidationError(
                f"Mask '{mp.name}' does not contain any pixel values matching JSON StencilValues "
                f"{sorted(expected_stencils)[:10]}..."
            )
        stencil_map = mask_img[:, :, best_idx].copy()
        channel_name = ch_names[best_idx]
    else:
        raise InputValidationError(f"Unsupported mask dimensions {mask_img.shape} in '{mp.name}'.")

    unique_vals = sorted(int(v) for v in np.unique(stencil_map).tolist() if v > 0)
    mismatch_warning: str | None = None
    if json_key and json_key.lower() != mp.name.lower():
        mismatch_warning = (
            f"JSON references mask key '{json_key}', associated with uploaded/bundled mask '{mp.name}' "
            f"({len(set(unique_vals) & expected_stencils)}/{len(expected_stencils)} stencil IDs matched)."
        )

    h, w = stencil_map.shape
    return ParsedMaskData(
        stencil_map=stencil_map,
        components=specs,
        stencil_channel=channel_name,
        json_mask_key=json_key,
        actual_mask_filename=mp.name,
        filename_mismatch_warning=mismatch_warning,
        unique_stencils=unique_vals,
        width=w,
        height=h,
    )
