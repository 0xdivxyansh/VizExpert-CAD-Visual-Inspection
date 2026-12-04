"""Explainable component presence decision engine and assembly-level verdict."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from app.inspection.component_extraction import ExtractedComponent
from app.inspection.feature_extraction import ComponentFeatures
from app.inspection.geometric_analysis import GeometricMeasurement
from app.inspection.registration import RegistrationResult


@dataclass
class ComponentDecision:
    """Final per-component presence, visibility, anomaly, and explanation payload."""

    presence_status: str  # PRESENT | ABSENT | UNCERTAIN | NOT_VISIBLE
    anomalies: List[str]
    explanation: str


def decide_component_status(
    comp: ExtractedComponent,
    feat: ComponentFeatures | None,
    reg: RegistrationResult,
    sensitivity: float = 0.5,
) -> ComponentDecision:
    """
    Decide PRESENT / ABSENT / UNCERTAIN / NOT_VISIBLE and independent anomaly flags.

    Sensitivity in [0.0, 1.0] (default 0.5): higher sensitivity is stricter on missing
    features and anomalies; lower sensitivity is more tolerant of lighting/noise.
    """
    if not comp.visible or feat is None:
        return ComponentDecision(
            presence_status="NOT_VISIBLE",
            anomalies=[],
            explanation=comp.visibility_reason,
        )

    if not reg.is_reliable:
        return ComponentDecision(
            presence_status="UNCERTAIN",
            anomalies=["POSSIBLE_MISALIGNMENT"],
            explanation=(
                f"Registration reliability ({reg.quality_score:.2f}) is below threshold; "
                "cannot reliably verify presence without risking false highlights."
            ),
        )

    # Smooth threshold scaling from sensitivity [0..1] -> offset [-0.08..+0.08]
    sens_shift = (sensitivity - 0.5) * 0.16
    anomalies: List[str] = []

    if comp.component_category == "structural":
        # Large structural bodies (box, mounting plates) have smooth interiors; judge by boundary recall + contrast
        present_edge_th = 0.35 + sens_shift * 0.5
        uncertain_edge_th = 0.22 + sens_shift * 0.5
        if feat.ring_edge_recall >= present_edge_th or (
            feat.ring_edge_recall >= uncertain_edge_th and feat.local_contrast >= 12.0
        ):
            status = "PRESENT"
            expl = (
                f"Structural component boundary verified: edge recall {feat.ring_edge_recall:.2f}, "
                f"local contrast {feat.local_contrast:.1f}."
            )
        elif feat.ring_edge_recall >= 0.14:
            status = "UNCERTAIN"
            expl = (
                f"Partial structural boundary match (edge recall {feat.ring_edge_recall:.2f}); "
                "requires operator review."
            )
        else:
            status = "ABSENT"
            expl = (
                f"Expected structural boundaries missing (edge recall {feat.ring_edge_recall:.2f}, "
                f"contrast {feat.local_contrast:.1f})."
            )
        return ComponentDecision(presence_status=status, anomalies=anomalies, explanation=expl)

    # Fasteners, washers, and medium/small hardware
    # Case 1: Blank missing spot (almost zero edge recall AND zero interior texture/gradient)
    if feat.ring_edge_recall < (0.15 + sens_shift * 0.4) and feat.core_grad_mean < 4.5 and feat.core_std < 4.0:
        return ComponentDecision(
            presence_status="ABSENT",
            anomalies=[],
            explanation=(
                f"Absent: expected edges and surface relief are missing "
                f"(boundary recall {feat.ring_edge_recall:.2f}, core gradient {feat.core_grad_mean:.1f}, "
                f"core std {feat.core_std:.1f})."
            ),
        )

    # Case 2: Empty circular mounting hole / uniform recess (low boundary recall AND smooth uniform interior)
    empty_hole_like = (
        feat.ring_edge_recall < (0.36 + sens_shift * 0.15)
        and feat.core50_edge_density < (0.048 + sens_shift * 0.12)
        and feat.core_grad_mean < (22.0 + sens_shift * 12.0)
        and feat.core50_std < 16.0
    )
    if empty_hole_like:
        return ComponentDecision(
            presence_status="ABSENT",
            anomalies=[],
            explanation=(
                f"Absent: region shows low boundary alignment ({feat.ring_edge_recall:.2f}) and smooth "
                f"uniform interior (core edge density {feat.core50_edge_density:.3f}, "
                f"core gradient {feat.core_grad_mean:.1f}), consistent with an empty mounting hole or blank surface."
            ),
        )

    # Case 3: Strong evidence of physical component presence (including rotated, tilted, or damaged parts)
    has_strong_presence = (
        (
            feat.ring_edge_recall >= (0.30 + sens_shift * 0.35)
            and (
                feat.core_grad_mean >= 11.0
                or feat.core_std >= 12.0
                or feat.core50_edge_density >= 0.05
            )
        )
        or (feat.ring_edge_recall >= 0.22 and feat.core_grad_mean >= 18.0 and feat.core_std >= 16.0)
        or (feat.ring_edge_recall >= 0.65 and feat.core_std >= 20.0)
        or (feat.ref_ncc is not None and feat.ref_ncc >= 0.80 and feat.ref_ssim is not None and feat.ref_ssim >= 0.72)
    )

    if has_strong_presence:
        status = "PRESENT"
        parts = [
            f"Present: boundary edge recall {feat.ring_edge_recall:.2f}",
            f"core edge density {feat.core50_edge_density:.3f}",
            f"core gradient {feat.core_grad_mean:.1f}",
        ]

        # Anomaly checks (kept separate from presence!)
        # 1. Reference-assisted appearance/rotation/damage discrepancy
        if feat.ref_ncc is not None and feat.ref_ssim is not None:
            ref_ncc_th = 0.72 + sens_shift * 0.25
            if feat.ref_ncc < ref_ncc_th or feat.ref_ssim < 0.60:
                if feat.ref_grad_ratio is not None and feat.ref_grad_ratio < 0.70:
                    anomalies.append("POSSIBLE_DAMAGE")
                    parts.append(
                        f"interior gradient dropped to {feat.ref_grad_ratio:.2f}x reference (NCC {feat.ref_ncc:.2f})"
                    )
                else:
                    anomalies.append("POSSIBLE_ORIENTATION_DEVIATION")
                    parts.append(
                        f"appearance shifted vs reference (NCC {feat.ref_ncc:.2f}, SSIM {feat.ref_ssim:.2f}) "
                        "while physical fastener structure remains present"
                    )
        else:
            # CAD-to-Real anomaly heuristics (no reference photo needed)
            if feat.core_grad_mean < 19.0 and feat.core_std < 16.0 and feat.ring_edge_recall >= 0.42:
                anomalies.append("POSSIBLE_DAMAGE")
                parts.append("reduced interior surface relief suggests possible surface damage/obscuration")

        return ComponentDecision(
            presence_status=status,
            anomalies=anomalies,
            explanation="; ".join(parts) + ".",
        )

    # Case 4: Ambiguous borderline evidence -> honest UNCERTAIN
    return ComponentDecision(
        presence_status="UNCERTAIN",
        anomalies=[],
        explanation=(
            f"Uncertain: partial edge/texture evidence (boundary recall {feat.ring_edge_recall:.2f}, "
            f"core gradient {feat.core_grad_mean:.1f}, evidence score {feat.evidence_score:.2f})."
        ),
    )


def attach_geometric_anomalies(
    decision: ComponentDecision,
    geom: GeometricMeasurement,
) -> ComponentDecision:
    """Append geometric tolerance violations as independent anomalies on present parts."""
    if decision.presence_status != "PRESENT" or not geom.tolerance_violations:
        return decision
    updated = list(decision.anomalies)
    for v in geom.tolerance_violations:
        if "shift" in v.lower() and "POSSIBLE_MISALIGNMENT" not in updated:
            updated.append("POSSIBLE_MISALIGNMENT")
        elif "size" in v.lower() and "POSSIBLE_SIZE_DEVIATION" not in updated:
            updated.append("POSSIBLE_SIZE_DEVIATION")
        elif "orientation" in v.lower() and "POSSIBLE_ORIENTATION_DEVIATION" not in updated:
            updated.append("POSSIBLE_ORIENTATION_DEVIATION")
    extra = "; ".join(geom.tolerance_violations)
    return ComponentDecision(
        presence_status=decision.presence_status,
        anomalies=updated,
        explanation=f"{decision.explanation} Geometric note: {extra}." if extra else decision.explanation,
    )


def compute_overall_decision(
    decisions: List[ComponentDecision],
    reg: RegistrationResult,
) -> Tuple[str, str]:
    """Compute overall assembly decision: FAIL, REVIEW, or PASS."""
    absent_cnt = sum(1 for d in decisions if d.presence_status == "ABSENT")
    uncertain_cnt = sum(1 for d in decisions if d.presence_status == "UNCERTAIN")
    present_cnt = sum(1 for d in decisions if d.presence_status == "PRESENT")
    anomaly_cnt = sum(1 for d in decisions if d.presence_status == "PRESENT" and d.anomalies)
    not_vis_cnt = sum(1 for d in decisions if d.presence_status == "NOT_VISIBLE")

    if absent_cnt > 0:
        return (
            "FAIL",
            f"FAIL: {absent_cnt} inspectable component(s) confidently absent "
            f"({present_cnt} present, {uncertain_cnt} uncertain, {not_vis_cnt} non-visible in view).",
        )
    if not reg.is_reliable or uncertain_cnt > 0 or anomaly_cnt > 0:
        return (
            "REVIEW",
            f"REVIEW: No missing components detected, but {uncertain_cnt} uncertain and "
            f"{anomaly_cnt} component anomaly/anomalies require engineering review "
            f"({not_vis_cnt} non-visible in this single camera view).",
        )
    return (
        "PASS",
        f"PASS (single-view scope): All {present_cnt} inspectable visible components verified present "
        f"with no anomalies ({not_vis_cnt} non-visible components excluded from single-view verification).",
    )
