# VizExpert User Guide

## 1. Starting the Application

Run from the repository root:
```powershell
.\start.ps1
```
Or start services manually in two terminals:
- Backend: `cd backend; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- Frontend: `cd frontend; npm run dev`

Open `http://localhost:5173`. Backend API docs are at `http://127.0.0.1:8000/docs`.

## 2. Running an Inspection

1. Navigate to **New Inspection**.
2. Choose **Bundled Assemblies** (Assembly 1 or Assembly 2) and pick a test photograph, **or** switch to **Custom Upload** to upload a CAD render, real photo, stencil mask (`.bmp`/`.png`), and JSON component mapping.
3. Choose **Mode 1: CAD-to-Real** (requires no defect-free real reference) or **Mode 2: Reference-Assisted** (uses a verified `BG_00` real reference when available).
4. Adjust detection sensitivity if needed and click **Start Inspection**. Progress updates reflect real backend CV stages.

## 3. Using the Inspection Workspace

- **Zoom & Pan:** Scroll to zoom, drag to pan, or toggle **Sync Pan/Zoom** to move CAD and Real viewports together.
- **Overlays:** Toggle **Boxes**, **Contours**, **Labels**, **Original Only**, adjust **Opacity**, or filter by **All / Present / Absent / Review**.
- **Bidirectional Selection:** Click any highlighted box/contour on either image to jump to its table row and open its **Component Details** panel (with CAD/Real crops, evidence score, detection explanation, and experimental 2D pixel geometry).

## 4. Exporting Reports

From the Inspection Workspace header or the **Reports** page, download:
- **PDF Report** (`vizexpert_<id>_report.pdf`)
- **Component CSV** (`vizexpert_<id>_components.csv`)
- **Structured JSON** (`vizexpert_<id>_report.json`)
- **Annotated CAD / Real JPGs**
