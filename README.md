# VizExpert — CAD-Based Industrial Visual Quality Inspection System

**VizExpert** is a full-stack industrial visual quality inspection platform that compares physical photographs of mechanical assemblies against CAD renders (`FG_00`), component stencil masks (`Mask_00_00`), and JSON component mappings (`0000.json`) to verify component presence, flag anomalies, visualize findings side by side, and export engineering inspection reports.

- **Live Web Application:** https://vizexpert-web.onrender.com
- **Live Backend Health Check:** https://vizexpert-api.onrender.com/api/health
- **Note:** Hosted on Render Free tier with a synthetic demonstration dataset (`data/synthetic_demo/`) in Public Demo Mode; first request after inactivity may take ~50s while the Free backend spins up.

---

## Original Problem Statements

1. **Problem Statement 1 — Component Presence Inspection (Implemented):** Identify every JSON-mapped CAD component against physical assembly photographs, highlight present and missing components, distinguish uncertain and camera-occluded (`NOT_VISIBLE`) parts, handle defective/modified test images, and generate structured component-wise inspection reports.
2. **Problem Statement 2 — Advanced Geometric Inspection Architecture (Designed + Experimental 2D):** Define a calibrated metrology architecture for physical location, dimension, orientation, and 3D pose verification, paired with uncalibrated experimental 2D pixel deviation metrics (`px` / `%`) where valid registration exists.

---

## Core Features

- **Channel-Aware CAD Mask Parsing:** Extracts component IDs from the active BGR stencil channel (Red channel in supplied datasets) without grayscale conversion loss, filters 1–2 px z-buffer occlusion slivers into `NOT_VISIBLE`, and associates mismatched JSON mask keys safely.
- **Structural Edge Chamfer Registration:** Aligns CAD renders to physical photographs using foreground-masked structural boundaries, with optional manual anchor points and SIFT+RANSAC fallback. Degrades gracefully to `UNCERTAIN` when alignment quality is unreliable.
- **Dual Inspection Modes:**
  - **Mode 1 (`cad_to_real`):** Compares CAD expectations directly against the real image without requiring a golden reference photo.
  - **Mode 2 (`reference_assisted`):** Aligns a verified physical reference (`BG_00`) via SIFT+RANSAC to sharpen rotation and surface-damage detection.
- **Interactive Inspection Workspace:** Synchronized pan/zoom CAD & Real viewports, vector SVG bounding boxes & contours, opacity controls, status filters, bidirectional table-to-image selection, and component-level inspection crops.
- **Session-Isolated Public Demo & Report Exports:** Supports PDF (ReportLab), UTF-8 CSV, structured JSON, and annotated JPG downloads with per-session history isolation, upload limits, and rate limiting.

---

## Architecture

```mermaid
flowchart LR
  WEB["React + TypeScript Static Site<br/>(Vite, Tailwind, Recharts, SVG Overlays)"] -->|"HTTPS REST + X-VizExpert-Session"| API["FastAPI Web Service<br/>(Uvicorn, Validation, Rate Limit, Exports)"]
  API --> CV["Hybrid Computer Vision Engine<br/>(OpenCV Headless, NumPy, SciPy)"]
  API --> DB["Database & Storage<br/>(SQLite Ephemeral Demo / PostgreSQL Prod)"]
```

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router, TanStack Query, Recharts, Vitest
- **Backend:** Python 3.10, FastAPI, Uvicorn, Pydantic, OpenCV (`opencv-python-headless`), NumPy, SciPy, Pillow, Pandas, SQLAlchemy, ReportLab, Pytest
- **Deployment:** GitHub + Render Blueprint (`render.yaml` — Python Web Service + Static Site with SPA rewrites)

---

## Computer Vision Methodology & Workflow

1. **Stage A–B (Validation & Preprocessing):** Validates image readability, resolution parity, pixel budget (`MAX_IMAGE_PIXELS`), and JSON schema; builds non-destructive grayscale, Gaussian, CLAHE, Canny, and Sobel gradient maps.
2. **Stage C (Mask Extraction):** Extracts clean component regions, bounding boxes, centroids, and contours while classifying zero-pixel or sub-pixel occlusion slivers as `NOT_VISIBLE`.
3. **Stage D (Registration):** Minimizes coarse-to-fine chamfer distance on structural CAD boundaries inside the foreground silhouette.
4. **Stage E–F (Evidence & Decision Engine):** Evaluates boundary edge recall, radial 45% core edge density, Sobel gradient energy, local contrast, and optional reference `NCC`/`SSIM` to emit `PRESENT`, `ABSENT`, `UNCERTAIN`, or `NOT_VISIBLE` plus independent anomaly tags (`POSSIBLE_DAMAGE`, `POSSIBLE_ORIENTATION_DEVIATION`, `POSSIBLE_MISALIGNMENT`, `POSSIBLE_SIZE_DEVIATION`).
5. **Stage G–H (Visualization & Reporting):** Generates annotated CAD/Real images, component crops, uncalibrated 2D pixel geometry, and `PASS` / `REVIEW` / `FAIL` verdicts.

---

## Dataset Requirements & Privacy

- Proprietary industrial evaluation datasets (`Assembly 1`, `Assembly 2`) remain **local-only** and are excluded from Git tracking via `.gitignore` because public redistribution rights have not been confirmed.
- A lightweight, non-proprietary **Synthetic Demonstration Dataset** (`data/synthetic_demo/`, generated by `scripts/generate_synthetic_demo.py`) is included so both local and deployed cloud environments can demonstrate `PASS` (`BG_00.png`), `FAIL` (`BG_00_MissingTopRight.png`), and `NOT_VISIBLE` (`rear_dowel_hidden`) out of the box.
- Users can also upload any compatible CAD render, real photo, stencil mask, and JSON mapping through the **New Inspection** page.

---

## Local Installation & Startup

### Prerequisites
- Python 3.10+
- Node.js 20+ and npm

### Setup
```bash
# Backend dependencies
cd backend
pip install -r requirements.txt

# Frontend dependencies
cd ../frontend
npm ci
```

### Run Locally (Windows)
```powershell
.\start.ps1
```
Or start manually in two terminals:
```bash
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend (http://localhost:5173)
cd frontend
npm run dev
```

---

## Environment Variables

See `.env.example` and `frontend/.env.example`.

| Variable | Scope | Description |
| :--- | :--- | :--- |
| `VIZEXPERT_ENV` | Backend | `development` or `production` |
| `PUBLIC_DEMO_MODE` | Backend | Enables per-session isolation, upload cleanup, and rate limits (`true` on Render) |
| `EPHEMERAL_STORAGE` | Backend | Displays ephemeral storage notice in `/api/health` and UI (`true` on Render Free) |
| `CORS_ORIGINS` | Backend | Comma-separated allowed frontend HTTPS origins |
| `DATABASE_URL` | Backend | Optional PostgreSQL/SQLite URI (defaults to local SQLite) |
| `CV_WORKERS` | Backend | Worker thread count (`1` recommended on Render 512 MB Free tier) |
| `MAX_UPLOAD_SIZE_BYTES` | Backend | Max upload bytes per file (default `52428800` in prod) |
| `MAX_IMAGE_PIXELS` | Backend | Max image pixel count (default `25000000`) |
| `VITE_API_BASE_URL` | Frontend | Deployed backend origin without trailing slash (blank locally for Vite proxy) |

---

## Render Deployment Guide

This repository includes a verified [`render.yaml`](render.yaml) Blueprint defining two Free-tier services:

1. **`vizexpert-api` (Python Web Service, `rootDir: backend`):**
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `/api/health`
2. **`vizexpert-web` (Static Site, `rootDir: frontend`):**
   - Build: `npm ci && npm run build`
   - Publish path: `dist`
   - SPA Rewrite: `/*` → `/index.html`

After deploying `vizexpert-api`, set `VITE_API_BASE_URL` on `vizexpert-web` to the backend's HTTPS URL, and set `CORS_ORIGINS` on `vizexpert-api` to the frontend's HTTPS URL.

> **Persistence Notice:** Render Free Web Services use an ephemeral filesystem; local SQLite history and artifacts reset across restarts/redeploys. For persistent production storage, attach a managed PostgreSQL instance (`DATABASE_URL`) and external object storage (S3/R2).

---

## Testing & Verification

```bash
# Backend CV & API tests
python -m pytest backend/tests -v

# Frontend build & unit tests
cd frontend
npm run build
npm test
```

- **Local Private Dataset Validation (`N = 64` visible evaluations across 5 supplied photographs):** `TP = 4`, `TN = 60`, `FP = 0`, `FN = 0` (`Precision = 1.000`, `Recall = 1.000`, `F1 = 1.000`), plus synthetic controlled tests and synthetic demo validation (`BG_00.png` → `PASS`, `BG_00_MissingTopRight.png` → `FAIL`).

---

## Known Limitations & Future Improvements

- **Uncalibrated Monocular Inputs:** Physical millimetre dimensions and `Z`-height standoff cannot be measured without intrinsic/extrinsic camera calibration and fiducial scale references (detailed in [docs/geometric_inspection.md](docs/geometric_inspection.md)).
- **Single-View Occlusion:** Components hidden from the active camera pose (`NOT_VISIBLE`) require multi-view stations for full assembly sign-off.
- **Future Upgrades:** Managed PostgreSQL + S3 artifact persistence, ChArUco/AprilTag calibration, structured-light 3D ICP inspection, and fine-tuned defect classifiers once large labelled datasets are collected.
