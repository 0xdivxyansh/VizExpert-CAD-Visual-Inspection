"""FastAPI REST API, session isolation, persistence, upload validation, and report export tests."""

from __future__ import annotations

import asyncio

import httpx

from app.core.database import init_db
from app.main import app

init_db()


def _call(method: str, url: str, session_id: str = "test_session_alpha", **kwargs) -> httpx.Response:
    headers = dict(kwargs.pop("headers", {}))
    headers["X-VizExpert-Session"] = session_id

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, url, headers=headers, **kwargs)

    return asyncio.run(_run())


def test_health_and_datasets_endpoints():
    r_health = _call("GET", "/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["datasets_available"] >= 1
    assert body["database_connected"] is True

    r_ds = _call("GET", "/api/datasets")
    assert r_ds.status_code == 200
    ds_list = r_ds.json()
    ids = {d["id"] for d in ds_list}
    assert "synthetic_demo" in ids

    r_comp = _call("GET", "/api/datasets/synthetic_demo/components")
    assert r_comp.status_code == 200
    assert len(r_comp.json()) == 10


def test_settings_persistence_and_reset():
    orig = _call("GET", "/api/settings").json()
    updated = dict(orig)
    updated["detection_sensitivity"] = 0.72
    r_put = _call("PUT", "/api/settings", json=updated)
    assert r_put.status_code == 200
    assert r_put.json()["detection_sensitivity"] == 0.72

    r_reset = _call("POST", "/api/settings/reset")
    assert r_reset.status_code == 200
    assert r_reset.json()["detection_sensitivity"] == 0.5


def test_inspection_lifecycle_session_isolation_and_reports():
    r_create = _call(
        "POST",
        "/api/inspections",
        session_id="session_owner_one",
        data={
            "dataset_id": "synthetic_demo",
            "test_case_id": "missing_tr",
            "inspection_mode": "cad_to_real",
            "run_sync": "true",
        },
    )
    assert r_create.status_code == 201
    created = r_create.json()
    insp_id = created["id"]
    assert created["status"] == "completed"
    assert created["overall_decision"] == "FAIL"
    assert created["absent_count"] == 2

    # Different session cannot view, download, or delete another session's inspection
    assert _call("GET", f"/api/inspections/{insp_id}", session_id="session_other_two").status_code == 404
    assert _call("GET", f"/api/inspections/{insp_id}/report/pdf", session_id="session_other_two").status_code == 404
    assert _call("DELETE", f"/api/inspections/{insp_id}", session_id="session_other_two").status_code == 404

    # Owner session can retrieve details, reports, artifacts, and delete
    r_det = _call("GET", f"/api/inspections/{insp_id}", session_id="session_owner_one")
    assert r_det.status_code == 200
    assert len(r_det.json()["components"]) == 10

    r_pdf = _call("GET", f"/api/inspections/{insp_id}/report/pdf", session_id="session_owner_one")
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    r_csv = _call("GET", f"/api/inspections/{insp_id}/report/csv", session_id="session_owner_one")
    assert r_csv.status_code == 200
    assert b"hex_bolt_tr" in r_csv.content

    r_json = _call("GET", f"/api/inspections/{insp_id}/report/json", session_id="session_owner_one")
    assert r_json.status_code == 200
    assert r_json.json()["overall_decision"] == "FAIL"

    r_art = _call("GET", f"/api/inspections/{insp_id}/artifacts/real_annotated.jpg", session_id="session_owner_one")
    assert r_art.status_code == 200

    assert _call("DELETE", f"/api/inspections/{insp_id}", session_id="session_owner_one").status_code == 204
    assert _call("GET", f"/api/inspections/{insp_id}", session_id="session_owner_one").status_code == 404


def test_invalid_upload_and_error_responses():
    assert _call("POST", "/api/inspections", data={"dataset_id": "nonexistent_ds"}).status_code == 404
    assert _call("POST", "/api/inspections", data={}).status_code == 400

    r_ext = _call(
        "POST",
        "/api/inspections",
        files={
            "cad_image": ("bad.txt", b"hello", "text/plain"),
            "real_image": ("r.png", b"x", "image/png"),
            "mask_image": ("m.bmp", b"x", "image/bmp"),
            "component_json": ("j.json", b"{}", "application/json"),
        },
    )
    assert r_ext.status_code == 400
