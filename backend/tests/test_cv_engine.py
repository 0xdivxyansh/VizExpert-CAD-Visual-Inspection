"""Comprehensive computer vision inspection engine unit and dataset validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.inspection.component_extraction import extract_components
from app.inspection.mask_parser import decode_stencil_mask
from app.inspection.pipeline import InspectionConfig, run_inspection_pipeline
from app.inspection.preprocessing import InputValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SYNTH_DEMO = PROJECT_ROOT / "data" / "synthetic_demo"
ASM1 = PROJECT_ROOT / "data" / "assembly_1"
ASM2 = PROJECT_ROOT / "data" / "assembly_2"
HAS_PRIVATE_DATA = (ASM1 / "Mask_00_00.bmp").exists() and (ASM2 / "Mask_00_00.bmp").exists()


@pytest.mark.skipif(not HAS_PRIVATE_DATA, reason="Private industrial datasets not present locally")
def test_mask_channel_decoding_and_mismatch_handling():
    # Assembly 1: JSON key matches Mask_00_00.bmp, Red channel holds 1..32
    p1 = decode_stencil_mask(ASM1 / "Mask_00_00.bmp", ASM1 / "0000.json")
    assert p1.stencil_channel == "R"
    assert len(p1.components) == 32
    assert p1.filename_mismatch_warning is None
    assert 24 in p1.unique_stencils

    # Assembly 2: JSON key is "0000_00.bmp" while actual file is "Mask_00_00.bmp"
    p2 = decode_stencil_mask(ASM2 / "Mask_00_00.bmp", ASM2 / "0000.json")
    assert p2.stencil_channel == "R"
    assert len(p2.components) == 32
    assert p2.filename_mismatch_warning is not None
    assert "0000_00.bmp" in p2.filename_mismatch_warning


@pytest.mark.skipif(not HAS_PRIVATE_DATA, reason="Private industrial datasets not present locally")
def test_component_visibility_filters_slivers():
    p1 = decode_stencil_mask(ASM1 / "Mask_00_00.bmp", ASM1 / "0000.json")
    c1 = extract_components(p1, min_inspectable_area=200)
    by_sv1 = {c.stencil_value: c for c in c1}
    assert by_sv1[2].visible is True  # box
    assert by_sv1[24].visible is True  # top-right hex nut
    assert by_sv1[29].visible is False  # 0 px
    assert by_sv1[1].visible is False  # side_cover sliver only

    p2 = decode_stencil_mask(ASM2 / "Mask_00_00.bmp", ASM2 / "0000.json")
    c2 = extract_components(p2, min_inspectable_area=200)
    by_sv2 = {c.stencil_value: c for c in c2}
    assert by_sv2[32].visible is True  # Box
    assert by_sv2[30].visible is True  # Bolts_M8_2
    assert by_sv2[31].visible is True  # Bolts_M8_1
    assert by_sv2[8].visible is False  # Small_Washer_2 sliver only


def test_invalid_inputs_raise_validation_error(tmp_path: Path):
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(InputValidationError):
        decode_stencil_mask(SYNTH_DEMO / "Mask_00_00.png", bad_json)

    # Synthetic resolution mismatch
    cad = tmp_path / "cad.png"
    real = tmp_path / "real.png"
    mask = tmp_path / "mask.bmp"
    js = tmp_path / "map.json"
    cv2.imwrite(str(cad), np.zeros((100, 100, 3), dtype=np.uint8))
    cv2.imwrite(str(real), np.zeros((120, 100, 3), dtype=np.uint8))
    m_arr = np.zeros((100, 100, 3), dtype=np.uint8)
    m_arr[20:80, 20:80, 2] = 1
    cv2.imwrite(str(mask), m_arr)
    js.write_text(json.dumps({"mask.bmp": [{"NodeId": 0, "Name": "part_a", "StencilValue": 1}]}), encoding="utf-8")
    with pytest.raises(InputValidationError, match="Resolution mismatch"):
        run_inspection_pipeline(cad, real, mask, js, tmp_path / "out")


def test_synthetic_controlled_present_vs_absent_and_unreliable_registration(tmp_path: Path):
    """Controlled synthetic verification of registration failure handling & presence."""
    h, w = 400, 500
    cad = np.zeros((h, w, 3), dtype=np.uint8)
    cv2.rectangle(cad, (80, 60), (420, 340), (140, 110, 70), -1)
    cv2.circle(cad, (160, 150), 32, (60, 60, 60), -1)
    cv2.circle(cad, (340, 250), 32, (60, 60, 60), -1)

    r_ch = np.zeros((h, w), dtype=np.uint8)
    r_ch[60:340, 80:420] = 1
    cv2.circle(r_ch, (160, 150), 32, 2, -1)
    cv2.circle(r_ch, (340, 250), 32, 3, -1)
    mask = np.zeros((h, w, 3), dtype=np.uint8)
    mask[:, :, 2] = r_ch

    # Real image shifted by (6, 4) with part 3 REMOVED and part 2 PRESENT with inner detail
    real = np.full((h, w, 3), 210, dtype=np.uint8)
    cv2.rectangle(real, (86, 64), (426, 344), (130, 130, 130), -1)
    cv2.circle(real, (166, 154), 32, (95, 95, 95), -1)
    cv2.polylines(real, [np.array([[150, 145], [166, 135], [182, 145], [182, 163], [166, 173], [150, 163]])], True, (240, 240, 240), 2)

    cad_p, real_p, mask_p, js_p = tmp_path / "cad.png", tmp_path / "real.png", tmp_path / "mask.bmp", tmp_path / "map.json"
    cv2.imwrite(str(cad_p), cad)
    cv2.imwrite(str(real_p), real)
    cv2.imwrite(str(mask_p), mask)
    js_p.write_text(
        json.dumps(
            {
                "mask.bmp": [
                    {"NodeId": 0, "Name": "plate", "StencilValue": 1},
                    {"NodeId": 0, "Name": "bolt_present", "StencilValue": 2},
                    {"NodeId": 0, "Name": "bolt_missing", "StencilValue": 3},
                ]
            }
        ),
        encoding="utf-8",
    )

    res = run_inspection_pipeline(cad_p, real_p, mask_p, js_p, tmp_path / "out1", InspectionConfig(min_inspectable_area=150))
    by_sv = {c["stencil_value"]: c for c in res["components"]}
    assert res["overall_decision"] == "FAIL"
    assert by_sv[1]["presence_status"] == "PRESENT"
    assert by_sv[2]["presence_status"] == "PRESENT"
    assert by_sv[3]["presence_status"] == "ABSENT"

    # Now feed blank unrelated image -> registration must fail gracefully and mark visible parts UNCERTAIN
    blank_real = np.full((h, w, 3), 120, dtype=np.uint8)
    blank_p = tmp_path / "blank.png"
    cv2.imwrite(str(blank_p), blank_real)
    res_unrel = run_inspection_pipeline(cad_p, blank_p, mask_p, js_p, tmp_path / "out2", InspectionConfig(min_inspectable_area=150))
    assert res_unrel["registration"]["is_reliable"] is False
    assert res_unrel["overall_decision"] == "REVIEW"
    assert all(c["presence_status"] == "UNCERTAIN" for c in res_unrel["components"])


def test_synthetic_demo_dataset_end_to_end(tmp_path: Path):
    """Verify the bundled non-proprietary synthetic demonstration dataset."""
    res_ok = run_inspection_pipeline(
        SYNTH_DEMO / "FG_00.png",
        SYNTH_DEMO / "BG_00.png",
        SYNTH_DEMO / "Mask_00_00.png",
        SYNTH_DEMO / "0000.json",
        tmp_path / "synth_ok",
        InspectionConfig(inspection_mode="cad_to_real"),
    )
    assert res_ok["overall_decision"] == "PASS"
    assert res_ok["summary"]["present_count"] == 9
    assert res_ok["summary"]["not_visible_components"] == 1

    res_fail = run_inspection_pipeline(
        SYNTH_DEMO / "FG_00.png",
        SYNTH_DEMO / "BG_00_MissingTopRight.png",
        SYNTH_DEMO / "Mask_00_00.png",
        SYNTH_DEMO / "0000.json",
        tmp_path / "synth_fail",
        InspectionConfig(inspection_mode="cad_to_real"),
    )
    by_sv = {c["stencil_value"]: c for c in res_fail["components"]}
    assert res_fail["overall_decision"] == "FAIL"
    assert by_sv[3]["presence_status"] == "ABSENT"
    assert by_sv[7]["presence_status"] == "ABSENT"
    assert by_sv[10]["presence_status"] == "NOT_VISIBLE"


@pytest.mark.skipif(not HAS_PRIVATE_DATA, reason="Private industrial datasets not present locally")
def test_real_dataset_assembly1_and_assembly2(tmp_path: Path):
    """Verify actual supplied test scenarios without hardcoding."""
    # Assembly 1 TestImage: top-right fastener (24) & washer (10) absent
    res_t1 = run_inspection_pipeline(
        ASM1 / "FG_00.png",
        ASM1 / "BG_00_TestImage.png",
        ASM1 / "Mask_00_00.bmp",
        ASM1 / "0000.json",
        tmp_path / "t1",
        InspectionConfig(inspection_mode="cad_to_real"),
    )
    by_sv1 = {c["stencil_value"]: c for c in res_t1["components"]}
    assert res_t1["overall_decision"] == "FAIL"
    assert by_sv1[24]["presence_status"] == "ABSENT"
    assert by_sv1[10]["presence_status"] == "ABSENT"
    assert by_sv1[25]["presence_status"] == "PRESENT"
    assert by_sv1[29]["presence_status"] == "NOT_VISIBLE"

    # Assembly 1 TestImage2 (Ref-Assisted): rotated top-right fastener remains PRESENT
    res_t2 = run_inspection_pipeline(
        ASM1 / "FG_00.png",
        ASM1 / "BG_00_TestImage2.png",
        ASM1 / "Mask_00_00.bmp",
        ASM1 / "0000.json",
        tmp_path / "t2",
        InspectionConfig(inspection_mode="reference_assisted"),
        reference_real_path=ASM1 / "BG_00.png",
    )
    by_sv2 = {c["stencil_value"]: c for c in res_t2["components"]}
    assert by_sv2[24]["presence_status"] == "PRESENT"
    assert len(by_sv2[24]["anomalies"]) > 0

    # Assembly 1 TestImage3 (Ref-Assisted): damaged top-left fastener (25) remains PRESENT with POSSIBLE_DAMAGE
    res_t3 = run_inspection_pipeline(
        ASM1 / "FG_00.png",
        ASM1 / "BG_00_TestImage3.png",
        ASM1 / "Mask_00_00.bmp",
        ASM1 / "0000.json",
        tmp_path / "t3",
        InspectionConfig(inspection_mode="reference_assisted"),
        reference_real_path=ASM1 / "BG_00.png",
    )
    by_sv3 = {c["stencil_value"]: c for c in res_t3["components"]}
    assert by_sv3[25]["presence_status"] == "PRESENT"
    assert "POSSIBLE_DAMAGE" in by_sv3[25]["anomalies"]

    # Assembly 2 BG_00 (CAD-to-Real): two upper M8 bolts (30, 31) ABSENT; lower/side bolts PRESENT
    res_a2 = run_inspection_pipeline(
        ASM2 / "FG_00.png",
        ASM2 / "BG_00.png",
        ASM2 / "Mask_00_00.bmp",
        ASM2 / "0000.json",
        tmp_path / "a2",
        InspectionConfig(inspection_mode="cad_to_real"),
    )
    by_sv_a2 = {c["stencil_value"]: c for c in res_a2["components"]}
    assert res_a2["overall_decision"] == "FAIL"
    assert by_sv_a2[30]["presence_status"] == "ABSENT"
    assert by_sv_a2[31]["presence_status"] == "ABSENT"
    assert by_sv_a2[28]["presence_status"] == "PRESENT"
    assert by_sv_a2[29]["presence_status"] == "PRESENT"
    assert by_sv_a2[15]["presence_status"] == "PRESENT"
    assert by_sv_a2[19]["presence_status"] == "PRESENT"
