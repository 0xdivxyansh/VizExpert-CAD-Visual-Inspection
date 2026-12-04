# System Design — VizExpert

## 1. Architectural Boundaries & Responsibilities

- **CV Engine (`backend/app/inspection/`):** Stateless, deterministic image processing functions accepting file paths and `InspectionConfig`, returning structured JSON dictionaries and image artifacts. Has zero dependency on FastAPI or SQLAlchemy.
- **API & Persistence (`backend/app/api/`, `backend/app/services/`, `backend/app/models/`):**
  - SQLite (`storage/vizexpert.db`) via SQLAlchemy 2.0 stores `InspectionRecord` and `AppSettingsRecord`.
  - Background `ThreadPoolExecutor` (2 workers) runs CV jobs asynchronously while persisting `progress_stage` and `progress_pct` for real-time frontend polling.
  - Security guards: file extension allowlists, 80 MB upload cap, UUID-scoped upload/output directories, and `Path.resolve()` containment checks against path traversal.
- **Frontend (`frontend/src/`):** React 18 + TypeScript + Tailwind CSS + TanStack Query + React Router + Recharts. Renders backend truth only—no client-side inspection calculations or fabricated metrics.

## 2. REST API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend & database connectivity + bundled dataset count |
| `GET` | `/api/overview` | Aggregated persisted KPI metrics and chart series |
| `GET` | `/api/datasets` | List bundled assemblies (`assembly_1`, `assembly_2`) |
| `GET` | `/api/datasets/{id}` | Dataset metadata + all 32 CAD component specs |
| `GET` | `/api/datasets/{id}/components` | Component list for Component Explorer |
| `GET` | `/api/datasets/{id}/files/{path}` | Cached dataset preview & component thumbnails |
| `POST` | `/api/inspections` | Launch sample or custom-upload inspection |
| `GET` | `/api/inspections` | List inspections with search/decision/dataset filters |
| `GET` | `/api/inspections/{id}` | Full inspection detail, registration, & component findings |
| `GET` | `/api/inspections/{id}/status` | Live stage & percentage progress polling |
| `GET` | `/api/inspections/{id}/components` | Component-level results list |
| `DELETE` | `/api/inspections/{id}` | Delete record and clean up stored artifacts |
| `GET` | `/api/inspections/{id}/artifacts/{path}` | Serve original/annotated images and component crops |
| `GET` | `/api/inspections/{id}/report/pdf` | Download ReportLab PDF inspection report |
| `GET` | `/api/inspections/{id}/report/csv` | Download component-wise UTF-8 CSV |
| `GET` | `/api/inspections/{id}/report/json` | Download structured JSON report |
| `GET` / `PUT` / `POST` | `/api/settings` & `/api/settings/reset` | Read, update, and reset inspection & tolerance settings |
