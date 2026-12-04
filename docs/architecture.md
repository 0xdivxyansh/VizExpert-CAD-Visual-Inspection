# VizExpert System Architecture

## 1. High-Level System Overview

VizExpert is a local-first industrial visual quality inspection platform structured in three decoupled layers:

```mermaid
flowchart LR
  UI["React + TypeScript Frontend<br/>(Vite, Tailwind, Recharts, SVG Overlays)"] -->|REST /api/*| API["FastAPI Backend<br/>(Routes, Validation, CORS, Exports)"]
  API --> SVC["Application Services<br/>(Datasets, Inspections, Reports, Settings)"]
  SVC --> CV["Hybrid Computer Vision Engine<br/>(Mask Parser, Chamfer Reg, Multi-Cue Features)"]
  SVC --> DB["SQLite + Local Storage<br/>(vizexpert.db, uploads/, outputs/)"]
```

- **Presentation Layer (`frontend/`):** Desktop-first engineering UI featuring a synchronized dual-viewport CAD/Real image inspector with crisp vector overlays, bidirectional table-to-image selection, component explorer, SQLite history browser, PDF/CSV/JSON report center, and architecture documentation page.
- **API & Service Layer (`backend/app/api/`, `backend/app/services/`):** Validated FastAPI endpoints, background CV task execution with stage-by-stage progress reporting, SQLAlchemy persistence, and ReportLab PDF / CSV / JSON report synthesis.
- **Computer Vision Engine (`backend/app/inspection/`):** Independent Python package (`preprocessing`, `mask_parser`, `component_extraction`, `registration`, `feature_extraction`, `geometric_analysis`, `presence_detection`, `visualization`, `pipeline`) strictly separated from HTTP and presentation concerns.

---

## 2. Implemented Baseline vs. Proposed Production Extension

| Capability | Implemented in VizExpert v1.0 | Proposed Production Metrology Extension |
| :--- | :--- | :--- |
| **Input & CAD Masks** | PNG/JPG/BMP decoding, BGR Red-channel stencil ID extraction, JSON association (including mismatched keys), z-buffer sliver filtering | Direct STEP/IGES/glTF CAD ingestion with automated synthetic multi-angle mask rendering |
| **Registration** | Structural edge chamfer alignment + optional manual anchor homography + SIFT/RANSAC reference alignment | ChArUco/AprilTag fixture pose + 3D Point-to-Plane ICP registration |
| **Presence Inspection** | Dual-mode: Mode 1 (CAD-to-Real) & Mode 2 (Reference-Assisted) emitting `PRESENT`, `ABSENT`, `UNCERTAIN`, `NOT_VISIBLE` + anomaly flags | Multi-view sensor fusion combining 2D appearance with 3D depth occupancy |
| **Geometric Measurement** | Experimental uncalibrated 2D pixel shift (`dx`, `dy` px), relative size delta (%), gradient axis orientation delta (°) | Calibrated metric measurements (`ΔX`, `ΔY`, `ΔZ`, `W`, `H`, `Ø` in mm; Roll/Pitch/Yaw in °) |
| **Decision Rules** | `FAIL` (absent part), `REVIEW` (uncertain / unreliable registration / anomaly), `PASS` (single-view visible scope) | Full GD&T datum-based assembly certification across multi-camera views |

---

## 3. Data Flow & Persistence

1. User triggers an inspection from a bundled dataset or custom upload via `POST /api/inspections`.
2. Backend creates a pending `InspectionRecord` in SQLite (`storage/vizexpert.db`) and executes `run_inspection_pipeline` in a worker thread, updating `progress_stage` (`validating` → `extracting` → `registering` → `comparing` → `annotating` → `finalizing` → `completed`).
3. Outputs (`cad_original.jpg`, `real_original.jpg`, `cad_annotated.jpg`, `real_annotated.jpg`, `crops/sv_*`) are written to `outputs/<inspection_id>/`, while structured findings and contours are persisted in SQLite.
4. Frontend polls `GET /api/inspections/{id}/status` until `completed`, then opens the Inspection Workspace.
