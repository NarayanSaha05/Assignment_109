"""Business logic: due-date calculation, status detection and date validation.

These functions are pure (no database or HTTP access) so they are easy to unit test.
"""

import re
from datetime import date, timedelta
from typing import Any, Mapping

STATUS_OVERDUE = "OVERDUE"
STATUS_ON_TRACK = "ON TRACK"

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def calculate_next_due_date(last_maintenance: date, interval_days: int) -> date:
    """next_due_date = last_maintenance_date + maintenance_interval_days."""
    return last_maintenance + timedelta(days=interval_days)


def determine_status(next_due_date: date, today: date) -> str:
    """OVERDUE only if the due date is strictly earlier than today.

    A machine that is due exactly today still has the whole day to be serviced,
    so it is reported as ON TRACK.
    """
    return STATUS_OVERDUE if next_due_date < today else STATUS_ON_TRACK


def parse_iso_date(value: str) -> date:
    """Parse a strict YYYY-MM-DD string. Raises ValueError for anything else."""
    if not isinstance(value, str) or not _ISO_DATE_PATTERN.match(value.strip()):
        raise ValueError("Date must be in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("Date is not a valid calendar date.") from None


def validate_maintenance_date(value: str, today: date) -> date:
    """Validate a new last_maintenance_date: a real date that is not in the future."""
    parsed = parse_iso_date(value)
    if parsed > today:
        raise ValueError("Last maintenance date cannot be in the future.")
    return parsed


def build_machine_view(row: Mapping[str, Any], today: date) -> dict:
    """Turn a database row into the API representation with computed fields."""
    last = date.fromisoformat(row["last_maintenance_date"])
    interval = int(row["maintenance_interval_days"])
    next_due = calculate_next_due_date(last, interval)
    return {
        "id": row["id"],
        "machine_name": row["machine_name"],
        "last_maintenance_date": last.isoformat(),
        "maintenance_interval_days": interval,
        "next_due_date": next_due.isoformat(),
        "days_until_due": (next_due - today).days,  # negative when overdue
        "status": determine_status(next_due, today),
    }
