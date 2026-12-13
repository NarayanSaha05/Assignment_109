"""Unit tests for the pure business logic in app/services.py."""

from datetime import date

import pytest

from app import services

TODAY = date(2026, 12, 13)


def test_next_due_date_adds_interval():
    assert services.calculate_next_due_date(date(2026, 12, 1), 30) == date(2026, 12, 31)


def test_next_due_date_crosses_month_and_year():
    assert services.calculate_next_due_date(date(2026, 12, 20), 30) == date(2027, 1, 19)


def test_next_due_date_handles_leap_year():
    assert services.calculate_next_due_date(date(2028, 2, 20), 10) == date(2028, 3, 1)


def test_status_overdue_when_due_before_today():
    assert services.determine_status(date(2026, 12, 12), TODAY) == "OVERDUE"


def test_status_on_track_when_due_today():
    assert services.determine_status(date(2026, 12, 13), TODAY) == "ON TRACK"


def test_status_on_track_when_due_in_future():
    assert services.determine_status(date(2026, 12, 14), TODAY) == "ON TRACK"


def test_build_machine_view_overdue():
    row = {"id": 1, "machine_name": "Lathe", "last_maintenance_date": "2026-09-01",
           "maintenance_interval_days": 30}
    view = services.build_machine_view(row, TODAY)
    assert view["next_due_date"] == "2026-10-01"
    assert view["status"] == "OVERDUE"
    assert view["days_until_due"] == -73


def test_build_machine_view_on_track():
    row = {"id": 2, "machine_name": "Press", "last_maintenance_date": "2026-12-01",
           "maintenance_interval_days": 30}
    view = services.build_machine_view(row, TODAY)
    assert view["next_due_date"] == "2026-12-31"
    assert view["status"] == "ON TRACK"
    assert view["days_until_due"] == 18


@pytest.mark.parametrize("value", [
    "13-12-2026", "2026/12/13", "2026-2-3", "", "abc", "2026-12-13T10:00",
    "2026-02-30", "2026-13-01", "'; DROP TABLE machines;--",
])
def test_parse_iso_date_rejects_bad_input(value):
    with pytest.raises(ValueError):
        services.parse_iso_date(value)


def test_parse_iso_date_accepts_valid_date():
    assert services.parse_iso_date("2026-12-13") == date(2026, 12, 13)


def test_validate_rejects_future_date():
    with pytest.raises(ValueError, match="future"):
        services.validate_maintenance_date("2026-12-14", TODAY)


def test_validate_accepts_today_and_past():
    assert services.validate_maintenance_date("2026-12-13", TODAY) == TODAY
    assert services.validate_maintenance_date("2020-01-01", TODAY) == date(2020, 1, 1)
