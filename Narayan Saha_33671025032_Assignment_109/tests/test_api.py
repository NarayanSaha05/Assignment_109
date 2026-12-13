"""Integration tests: HTTP API + SQLite, using a temporary database file."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app, get_today

FIXED_TODAY = date(2026, 12, 13)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MMS_DB_PATH", str(tmp_path / "test.db"))
    database.init_db(seed=False)
    # Known rows so results are deterministic (today is pinned below).
    database.create_machine("Lathe", "2026-09-01", 30)     # due 2026-10-01 -> OVERDUE
    database.create_machine("Press", "2026-12-01", 30)     # due 2026-12-31 -> ON TRACK
    database.create_machine("Edge", "2026-09-14", 90)      # due 2026-12-13 -> ON TRACK (today)
    app.dependency_overrides[get_today] = lambda: FIXED_TODAY
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def by_name(machines, name):
    return next(m for m in machines if m["machine_name"] == name)


# ------------------------------------------------------------------ GET ---
def test_get_machines_returns_all_with_computed_fields(client):
    response = client.get("/api/machines")
    assert response.status_code == 200
    machines = response.json()
    assert len(machines) == 3
    lathe = by_name(machines, "Lathe")
    assert lathe["next_due_date"] == "2026-10-01"
    assert lathe["status"] == "OVERDUE"
    assert set(lathe) == {"id", "machine_name", "last_maintenance_date",
                          "maintenance_interval_days", "next_due_date",
                          "days_until_due", "status"}


def test_overdue_detection_and_boundary(client):
    machines = client.get("/api/machines").json()
    assert by_name(machines, "Lathe")["status"] == "OVERDUE"
    assert by_name(machines, "Press")["status"] == "ON TRACK"
    assert by_name(machines, "Edge")["status"] == "ON TRACK"      # due exactly today
    assert by_name(machines, "Edge")["days_until_due"] == 0


# ----------------------------------------------------------------- POST ---
def test_update_success_changes_status_and_persists(client):
    lathe_id = by_name(client.get("/api/machines").json(), "Lathe")["id"]
    response = client.post("/api/maintenance-update",
                           json={"id": lathe_id, "last_maintenance_date": "2026-12-10"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["machine"]["next_due_date"] == "2027-01-09"
    assert body["machine"]["status"] == "ON TRACK"

    after = by_name(client.get("/api/machines").json(), "Lathe")
    assert after["last_maintenance_date"] == "2026-12-10"
    assert after["status"] == "ON TRACK"


def test_update_unknown_machine_returns_404(client):
    response = client.post("/api/maintenance-update",
                           json={"id": 9999, "last_maintenance_date": "2026-12-10"})
    assert response.status_code == 404
    assert response.json()["success"] is False


@pytest.mark.parametrize("bad_date", [
    "2026-12-14",          # future
    "13-12-2026",          # wrong format
    "2026-02-30",          # impossible date
    "not-a-date",
    "'; DROP TABLE x;",    # injection attempt (also wrong length)
])
def test_update_rejects_invalid_dates(client, bad_date):
    response = client.post("/api/maintenance-update", json={"id": 1, "last_maintenance_date": bad_date})
    assert response.status_code == 422
    assert response.json()["success"] is False


@pytest.mark.parametrize("payload", [
    {},
    {"id": 1},
    {"last_maintenance_date": "2026-12-10"},
    {"id": 0, "last_maintenance_date": "2026-12-10"},
    {"id": -5, "last_maintenance_date": "2026-12-10"},
    {"id": "1", "last_maintenance_date": "2026-12-10"},
    {"id": True, "last_maintenance_date": "2026-12-10"},
    {"id": 1, "last_maintenance_date": 20261210},
    {"id": 1, "last_maintenance_date": "2026-12-10", "extra": "x"},
])
def test_update_rejects_invalid_payloads(client, payload):
    response = client.post("/api/maintenance-update", json=payload)
    assert response.status_code == 422


def test_update_rejects_malformed_json(client):
    response = client.post("/api/maintenance-update", content="{not json",
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_failed_update_does_not_change_data(client):
    before = client.get("/api/machines").json()
    client.post("/api/maintenance-update", json={"id": 1, "last_maintenance_date": "2099-01-01"})
    assert client.get("/api/machines").json() == before


# --------------------------------------------------- database / frontend ---
def test_seed_creates_at_least_five_records_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("MMS_DB_PATH", str(tmp_path / "seed.db"))
    database.init_db()
    first = len(database.get_all_machines())
    assert first >= 5
    database.init_db()
    assert len(database.get_all_machines()) == first


def test_dashboard_page_and_assets_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Machine Maintenance Scheduler" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_security_headers_present(client):
    headers = client.get("/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in headers["content-security-policy"]


def test_unknown_route_returns_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json()["success"] is False
