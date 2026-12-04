# VizExpert Test & Validation Report

## 1. Automated Test Suite Summary

| Suite | Command | Scope | Result |
| :--- | :--- | :--- | :--- |
| **Backend CV & API (`pytest`)** | `python -m pytest backend/tests -v` | Mask decoding, sliver filtering, invalid input rejection, synthetic controlled present/absent/unreliable-registration test, real Assembly 1 & 2 validation, REST API CRUD, SQLite persistence, PDF/CSV/JSON report exports | **10 passed, 0 failed** |
| **Frontend Build & Typecheck** | `cd frontend && npm run build` | TypeScript strict compilation (`tsc -b`) + Vite production bundle | **Passed (0 errors)** |
| **Frontend Unit Tests (`vitest`)** | `cd frontend && npm test` | Accessible status badges, `DualImageInspector` zoom/filter/original toggle, SVG annotation click selection | **2 passed, 0 failed** |

---

## 2. Quantitative Evaluation on Supplied Real & Test Images

Evaluated across **64 visible component evaluations** (`14 × 4` in Assembly 1 + `8 × 1` in Assembly 2; occluded components excluded as `NOT_VISIBLE`):

| Dataset & Image | Mode | Registration (`q`, shift) | Decision | Present | Absent | Uncertain | Anomalies | Key Findings |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| Assembly 1 `BG_00.png` | Mode 1 (CAD-to-Real) | `0.622`, `(-1.0, 0.0)` px | **PASS** | 14 | 0 | 0 | 0 | All 14 visible components verified present |
| Assembly 1 `BG_00_TestImage.png` | Mode 1 (CAD-to-Real) | `0.553`, `(-1.0, 0.0)` px | **FAIL** | 12 | 2 | 0 | 0 | `large_washer_1` (SV 10) & `hex nut ...1.021` (SV 24) `ABSENT` |
| Assembly 1 `BG_00_TestImage2.png` | Mode 2 (Ref-Assisted) | `0.623`, `(-2.0, 0.0)` px | **REVIEW** | 14 | 0 | 0 | 2 | SV 10 & SV 24 remain `PRESENT` with `POSSIBLE_ORIENTATION_DEVIATION` |
| Assembly 1 `BG_00_TestImage3.png` | Mode 2 (Ref-Assisted) | `0.626`, `(-1.0, 0.0)` px | **REVIEW** | 14 | 0 | 0 | 2 | SV 25 `PRESENT` with `POSSIBLE_DAMAGE`; SV 7 `POSSIBLE_ORIENTATION_DEVIATION` |
| Assembly 2 `BG_00.png` | Mode 1 (CAD-to-Real) | `0.606`, `(-4.0, 9.0)` px | **FAIL** | 6 | 2 | 0 | 0 | `Bolts_M8_2` (SV 30) & `Bolts_M8_1` (SV 31) `ABSENT`; lower/side bolts `PRESENT` |

### Absent-Component Detection Metrics (64 Visible Evaluations Across 5 Supplied Images)

- **True Positives (TP):** `4` (`SV=10, 24` in `TestImage`; `SV=30, 31` in Assembly 2)
- **True Negatives (TN):** `60`
- **False Positives (FP):** `0`
- **False Negatives (FN):** `0`
- **Precision:** `1.000`
- **Recall:** `1.000`
- **F1 Score:** `1.000`

> **Small Dataset Disclosure:** Because only 5 real/test photographs across 2 assemblies were provided, these scores demonstrate correctness on the supplied evaluation set and synthetic controlled cases, **not** statistically calibrated production accuracy across unseen lighting, materials, or camera viewpoints.

---

## 3. Live Browser & Lighthouse Verification (Chrome DevTools MCP)

- **Tested Pages:** Overview (`/`), New Inspection (`/new`), Inspection Workspace (`/inspections/:id`), Component Explorer (`/explorer`), Inspection History (`/history`), Reports (`/reports`), System Architecture (`/architecture`), Settings (`/settings`).
- **Live E2E Flows Verified:** Ran bundled inspections through the UI & Vite proxy, verified SQLite persistence, tested PDF/CSV/JSON report endpoints (all HTTP `200`), tested row-to-image selection, and confirmed `0` console errors after fixing passive `wheel` listeners.
- **Responsive Viewports Verified (Zero Horizontal Overflow):**
  - `1920 × 1080`
  - `1440 × 900`
  - `1280 × 800`
  - `768 × 1024` (`scrollWidth <= innerWidth`, `overflowX: false`)
  - `390 × 844` (emulated mobile: `innerWidth: 390`, `scrollWidth: 390`, `overflowX: false`)
- **Lighthouse Desktop Audit (`http://127.0.0.1:5173/history` after contrast & metadata refinement):**
  - **Accessibility:** `100`
  - **Best Practices:** `100`
  - **SEO:** `91`
