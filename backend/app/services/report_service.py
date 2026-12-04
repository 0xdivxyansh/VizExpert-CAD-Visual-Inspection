"""PDF, CSV, and JSON inspection report generation."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_csv_bytes(inspection: Dict[str, Any]) -> bytes:
    """Export component-level findings as UTF-8 CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "inspection_id",
            "dataset_name",
            "inspection_mode",
            "stencil_value",
            "component_name",
            "category",
            "visibility_status",
            "presence_status",
            "anomalies",
            "evidence_score",
            "clean_pixel_area",
            "cad_bbox",
            "real_bbox",
            "measurement_availability",
            "displacement_px",
            "size_deviation_pct",
            "orientation_delta_deg",
            "detection_explanation",
        ]
    )
    for c in inspection.get("components", []):
        g = c.get("geometry", {}) or {}
        writer.writerow(
            [
                inspection["id"],
                inspection["dataset_name"],
                inspection["inspection_mode"],
                c["stencil_value"],
                c["name"],
                c.get("component_category", ""),
                c["visibility_status"],
                c["presence_status"],
                "; ".join(c.get("anomalies", [])),
                c.get("evidence_score", 0.0),
                c.get("clean_pixel_area", 0),
                json.dumps(c.get("cad_bbox")),
                json.dumps(c.get("real_bbox")),
                c.get("measurement_availability", "UNAVAILABLE"),
                g.get("displacement_px", ""),
                g.get("size_deviation_pct", ""),
                g.get("orientation_delta_deg", ""),
                c.get("detection_explanation", ""),
            ]
        )
    return buf.getvalue().encode("utf-8")


def generate_json_bytes(inspection: Dict[str, Any]) -> bytes:
    """Export structured inspection report JSON."""
    payload = {
        "report_schema": "vizexpert.inspection.v1",
        "id": inspection["id"],
        "created_at": inspection["created_at"],
        "dataset_id": inspection["dataset_id"],
        "dataset_name": inspection["dataset_name"],
        "test_image_name": inspection["test_image_name"],
        "inspection_mode": inspection["inspection_mode"],
        "overall_decision": inspection["overall_decision"],
        "decision_summary": inspection["decision_summary"],
        "duration_ms": inspection["duration_ms"],
        "image_dimensions": inspection.get("image_dimensions", {}),
        "mask_metadata": inspection.get("mask_metadata", {}),
        "registration": inspection.get("registration", {}),
        "config": inspection.get("config", {}),
        "summary": {
            "total_components": inspection["total_components"],
            "visible_components": inspection["visible_components"],
            "not_visible_components": inspection["not_visible_components"],
            "present_count": inspection["present_count"],
            "absent_count": inspection["absent_count"],
            "uncertain_count": inspection["uncertain_count"],
            "anomaly_count": inspection["anomaly_count"],
        },
        "components": [
            {k: v for k, v in c.items() if k not in ("cad_contours", "real_contours")}
            for c in inspection.get("components", [])
        ],
    }
    return json.dumps(payload, indent=2, default=str).encode("utf-8")


def generate_pdf_bytes(inspection: Dict[str, Any], artifact_dir: Path) -> bytes:
    """Generate a professional industrial PDF inspection report with ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"VizExpert Inspection Report - {inspection['id']}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VizTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#152330"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "VizSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "VizH2",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#245B78"),
        spaceBefore=8,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle("VizCell", parent=styles["Normal"], fontSize=7.5, leading=9.5)

    story = [
        Paragraph("VizExpert — CAD-Based Industrial Visual Inspection Report", title_style),
        Paragraph(
            f"Inspection ID: <b>{inspection['id']}</b> &nbsp;|&nbsp; Date: {inspection['created_at']} &nbsp;|&nbsp; "
            f"Mode: <b>{inspection['inspection_mode']}</b>",
            sub_style,
        ),
    ]

    decision = inspection.get("overall_decision") or "REVIEW"
    dec_color = "#15803D" if decision == "PASS" else ("#DC2626" if decision == "FAIL" else "#B7791F")
    reg = inspection.get("registration", {})
    meta_rows = [
        ["Dataset", inspection["dataset_name"], "Overall Decision", Paragraph(f"<b><font color='{dec_color}'>{decision}</font></b>", cell_style)],
        ["Inspected Image", inspection["test_image_name"], "Duration", f"{inspection['duration_ms']} ms"],
        [
            "Component Counts",
            f"Present: {inspection['present_count']} | Absent: {inspection['absent_count']} | "
            f"Uncertain: {inspection['uncertain_count']} | Not Visible: {inspection['not_visible_components']}",
            "Registration",
            f"{reg.get('method', 'N/A')} (score {reg.get('quality_score', 0):.2f}, shift {reg.get('shift_x_px', 0)}/{reg.get('shift_y_px', 0)} px)",
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[30 * mm, 64 * mm, 30 * mm, 58 * mm])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F4F6F8")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F4F6F8")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3E9")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.extend([meta_tbl, Spacer(1, 6), Paragraph(inspection.get("decision_summary") or "", cell_style)])

    # Side-by-side annotated CAD and Real images
    cad_img = artifact_dir / "cad_annotated.jpg"
    real_img = artifact_dir / "real_annotated.jpg"
    if cad_img.exists() and real_img.exists():
        story.append(Paragraph("Annotated CAD Reference vs. Real Assembly Comparison", h2_style))
        img_tbl = Table(
            [
                [Paragraph("<b>CAD Reference (Mask &amp; Status)</b>", cell_style), Paragraph("<b>Real Photograph (Projected Findings)</b>", cell_style)],
                [RLImage(str(cad_img), width=86 * mm, height=64.5 * mm), RLImage(str(real_img), width=86 * mm, height=64.5 * mm)],
            ],
            colWidths=[91 * mm, 91 * mm],
        )
        img_tbl.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3E9")),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("PADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(img_tbl)

    # Component-level findings table
    story.append(Paragraph("Component-Wise Inspection Findings", h2_style))
    comp_rows = [["SV", "Component Name", "Visibility", "Status", "Evidence", "Anomalies / Notes"]]
    for c in inspection.get("components", []):
        anoms = ", ".join(c.get("anomalies", []))
        note_txt = anoms if anoms else c.get("detection_explanation", "")[:95]
        comp_rows.append(
            [
                str(c["stencil_value"]),
                Paragraph(c["name"], cell_style),
                c["visibility_status"],
                c["presence_status"],
                f"{c.get('evidence_score', 0.0):.2f}",
                Paragraph(note_txt, cell_style),
            ]
        )
    comp_tbl = Table(comp_rows, colWidths=[10 * mm, 44 * mm, 22 * mm, 22 * mm, 16 * mm, 68 * mm], repeatRows=1)
    comp_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#152330")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE3E9")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(comp_tbl)

    # Limitations & Configuration footer
    story.append(Paragraph("Detection Scope, Calibration Notice & Configuration", h2_style))
    cfg = inspection.get("config", {})
    story.append(
        Paragraph(
            "Single-view inspection evaluates only components visible in the active camera pose; occluded/non-visible "
            "components are explicitly reported as NOT_VISIBLE and never imply full 3D assembly certification. "
            "2D geometric metrics are expressed in uncalibrated pixels/relative percentages without physical millimetre claims. "
            f"Configuration: sensitivity={cfg.get('sensitivity', 0.5)}, min_area={cfg.get('min_inspectable_area', 200)} px, "
            f"registration_threshold={cfg.get('registration_quality_threshold', 0.35)}.",
            cell_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
