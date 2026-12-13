"""SQLite data-access layer for the Machine Maintenance Scheduler.

All SQL lives in this module. Every query is parameterised (``?`` placeholders),
which protects the application against SQL injection.
"""

import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator, Optional

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS machines (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_name              TEXT    NOT NULL UNIQUE,
    last_maintenance_date     TEXT    NOT NULL,
    maintenance_interval_days INTEGER NOT NULL CHECK (maintenance_interval_days > 0)
)
"""

# (machine_name, days since last maintenance at seeding time, interval in days).
# Dates are computed relative to the day of seeding so the sample data always
# contains a realistic mix of OVERDUE and ON TRACK machines, including one
# machine that falls due exactly today (boundary case -> ON TRACK).
SEED_MACHINES = [
    ("CNC Milling Machine A1", 120, 90),      # overdue by 30 days
    ("Hydraulic Press H2", 20, 60),           # on track
    ("Conveyor Belt C3", 200, 180),           # overdue by 20 days
    ("Industrial Robot Arm R4", 45, 120),     # on track
    ("Air Compressor AC5", 95, 90),           # overdue by 5 days
    ("Packaging Line P6", 10, 30),            # on track
    ("Laser Cutter L7", 90, 90),              # due today -> on track
]


def get_db_path() -> Path:
    """Return the database file path (override with the MMS_DB_PATH variable)."""
    return Path(os.environ.get("MMS_DB_PATH", BASE_DIR / "app.db"))


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, roll back on error, always close."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    """Create the machines table and, if it is empty, insert the sample data."""
    with get_connection() as conn:
        conn.execute(CREATE_TABLE_SQL)
        count = conn.execute("SELECT COUNT(*) FROM machines").fetchone()[0]
        if seed and count == 0:
            today = date.today()
            rows = [
                (name, (today - timedelta(days=days_ago)).isoformat(), interval)
                for name, days_ago, interval in SEED_MACHINES
            ]
            conn.executemany(
                "INSERT INTO machines "
                "(machine_name, last_maintenance_date, maintenance_interval_days) "
                "VALUES (?, ?, ?)",
                rows,
            )
            logger.info("Seeded %d sample machines into %s", len(rows), get_db_path())
        else:
            logger.info("Database ready (%d existing machines)", count)


def get_all_machines() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, machine_name, last_maintenance_date, maintenance_interval_days "
            "FROM machines ORDER BY id"
        ).fetchall()


def get_machine(machine_id: int) -> Optional[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, machine_name, last_maintenance_date, maintenance_interval_days "
            "FROM machines WHERE id = ?",
            (machine_id,),
        ).fetchone()


def create_machine(name: str, last_maintenance_date: str, interval_days: int) -> int:
    """Insert one machine and return its new id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO machines "
            "(machine_name, last_maintenance_date, maintenance_interval_days) "
            "VALUES (?, ?, ?)",
            (name, last_maintenance_date, interval_days),
        )
        return cursor.lastrowid


def update_last_maintenance_date(machine_id: int, new_date: str) -> bool:
    """Set a machine's last maintenance date. Returns False if the id is unknown."""
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE machines SET last_maintenance_date = ? WHERE id = ?",
            (new_date, machine_id),
        )
        return cursor.rowcount > 0
