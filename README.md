# Assignment_109
[README.md](https://github.com/user-attachments/files/36291225/README.md)
# Machine Maintenance Scheduler

| | |
|---|---|
| **Candidate Name** | Narayan Saha |
| **Roll Number** | 33671025032 |
| **Assignment ID** | **109** |
| **Assignment Name** | 109. The Machine Maintenance Scheduler |

## 1. Project Overview

An industrial equipment monitoring dashboard that tracks periodic machine servicing.
For every machine the application calculates

```
next_due_date = last_maintenance_date + maintenance_interval_days
```

and marks the machine **OVERDUE** when `next_due_date` is earlier than today, otherwise
**ON TRACK**. Overdue machines are highlighted in red. A user can log a freshly completed
service from the dashboard; the change is written to SQLite and the dashboard refreshes.

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+ (developed on 3.12), FastAPI, Uvicorn |
| Database | SQLite (`app.db`, standard-library `sqlite3`) |
| Frontend | HTML, CSS, Vanilla JavaScript (no framework, no build step) |
| Tests | pytest + FastAPI TestClient (httpx) |
| API testing | Swagger UI (`/docs`) or Postman / Bruno |

## 3. Folder Structure

```
machine_maintenance_scheduler/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, routes, error handlers, security headers
│   ├── database.py      # All SQLite access, table creation, sample data seeding
│   ├── services.py      # Business logic: due date, status, date validation
│   └── models.py        # Pydantic request/response schemas
├── static/
│   ├── index.html       # Dashboard page
│   ├── style.css        # Responsive industrial styling
│   └── app.js           # Calls the API and renders the dashboard
├── tests/
│   ├── test_services.py # Unit tests (pure business logic)
│   └── test_api.py      # API + SQLite integration tests
├── app.db               # Pre-populated SQLite database (7 sample machines)
├── requirements.txt
├── pytest.ini
├── .gitignore
└── README.md
```

## 4. Installation and Setup

Prerequisite: **Python 3.10 or newer** and `pip`.

### Windows (PowerShell)

```powershell
cd path\to\machine_maintenance_scheduler
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

### macOS / Linux

```bash
cd machine_maintenance_scheduler
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 5. Running the Application

```bash
python -m uvicorn app.main:app --reload --port 8000
```

| URL | Purpose |
|---|---|
| http://127.0.0.1:8000/ | Dashboard |
| http://127.0.0.1:8000/docs | Swagger UI (interactive API docs) |

Run the command from the project root (the folder containing `app/`).
On start-up the application creates the `machines` table if needed and inserts the sample
machines **only when the table is empty**, so the shipped `app.db` is never overwritten.
To start from scratch, delete `app.db` and start the server again.

Optional environment variable: `MMS_DB_PATH` - use a different database file.

## 6. API Documentation

### `GET /api/machines`

Returns every machine with its calculated fields.

```json
[
  {
    "id": 1,
    "machine_name": "CNC Milling Machine A1",
    "last_maintenance_date": "2026-08-15",
    "maintenance_interval_days": 90,
    "next_due_date": "2026-11-13",
    "days_until_due": -30,
    "status": "OVERDUE"
  }
]
```

`status` is `"OVERDUE"` or `"ON TRACK"`. `days_until_due` is negative for overdue machines.

### `POST /api/maintenance-update`

Logs a completed service.

Request:

```json
{ "id": 1, "last_maintenance_date": "2026-12-10" }
```

Success - `200 OK`:

```json
{
  "success": true,
  "message": "Maintenance recorded for CNC Milling Machine A1.",
  "machine": { "id": 1, "machine_name": "CNC Milling Machine A1",
               "last_maintenance_date": "2026-12-10", "maintenance_interval_days": 90,
               "next_due_date": "2027-03-10", "days_until_due": 87, "status": "ON TRACK" }
}
```

Validation rules and error responses (all errors use `{"success": false, "error": "..."}`):

| Situation | HTTP status | Example `error` |
|---|---|---|
| Unknown machine id | 404 | `Machine with id 9999 not found.` |
| Date in the future | 422 | `Last maintenance date cannot be in the future.` |
| Wrong format (not `YYYY-MM-DD`) | 422 | `Date must be in YYYY-MM-DD format.` |
| Impossible date (`2026-02-30`) | 422 | `Date is not a valid calendar date.` |
| Missing field, `id` not a positive integer, extra fields, malformed JSON | 422 | `Validation failed` (+ `details` list) |
| Unexpected database failure | 500 | `A database error occurred.` |

Sample cURL:

```bash
curl http://127.0.0.1:8000/api/machines
curl -X POST http://127.0.0.1:8000/api/maintenance-update \
     -H "Content-Type: application/json" \
     -d '{"id":1,"last_maintenance_date":"2026-12-10"}'
```

## 7. Database Details

File: `app.db` (SQLite). One table:

```sql
CREATE TABLE machines (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_name              TEXT    NOT NULL UNIQUE,
    last_maintenance_date     TEXT    NOT NULL,            -- ISO date YYYY-MM-DD
    maintenance_interval_days INTEGER NOT NULL CHECK (maintenance_interval_days > 0)
);
```

The next due date and status are **calculated on every request** and are not stored,
so they can never become stale.

Sample data (generated by the application at first start-up on 2026-12-13):

| id | machine_name | last_maintenance_date | interval (days) | status on 2026-12-13 |
|---|---|---|---|---|
| 1 | CNC Milling Machine A1 | 2026-08-15 | 90 | OVERDUE |
| 2 | Hydraulic Press H2 | 2026-11-23 | 60 | ON TRACK |
| 3 | Conveyor Belt C3 | 2026-05-27 | 180 | OVERDUE |
| 4 | Industrial Robot Arm R4 | 2026-10-29 | 120 | ON TRACK |
| 5 | Air Compressor AC5 | 2026-09-09 | 90 | OVERDUE |
| 6 | Packaging Line P6 | 2026-12-03 | 30 | ON TRACK |
| 7 | Laser Cutter L7 | 2026-09-14 | 90 | ON TRACK (due today) |

## 8. Testing

```bash
python -m pytest
```

44 automated tests cover:

- Due-date calculation (month/year rollover, leap year).
- OVERDUE vs ON TRACK, including the boundary where the due date is exactly today.
- `GET /api/machines` fields and values.
- `POST /api/maintenance-update`: success, persistence, status change after update.
- Invalid input: future date, bad format, impossible date, missing fields, wrong types,
  `id` of 0 / negative / string / boolean, extra fields, malformed JSON, SQL-injection text.
- Unknown machine id (404) and unknown route (JSON 404).
- Database seeding (5+ records, idempotent), dashboard and static files served,
  security headers.

Tests use a temporary database and a pinned "today" (2026-12-13), so they never touch `app.db`
and always give the same result.

Manual testing: open `/docs` in the browser, or import the cURL commands above into
Postman / Bruno.

## 9. Security and Quality Notes

- All SQL uses parameterised queries (no SQL injection).
- Strict input validation (Pydantic + business rules); unknown JSON fields are rejected.
- The dashboard builds the page with `textContent` (never `innerHTML`), preventing XSS.
- Security headers: `Content-Security-Policy`, `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy`. No inline scripts or styles are used.
- Internal errors return a generic message; details are written to the server log.
- Logging of requests, updates, rejected input and errors (Python `logging`).
- Frontend and API share one origin, so CORS is not required.

## 10. Assumptions and Possible Improvements

Assumptions

- "Today" is the server's local date. A machine due **exactly today** is ON TRACK
  (it is overdue only when the due date is strictly earlier than today).
- A service cannot be logged with a future date.
- The update endpoint changes only `last_maintenance_date`; machine names and intervals
  are fixed sample data (adding/removing machines was outside the assignment scope).
- Sample dates are relative to the day the database was first created. As real time passes,
  more machines will become OVERDUE - this is expected, because status is calculated live.

Possible improvements

- Endpoints to add / edit / delete machines and change intervals.
- Maintenance history table (every service logged, not only the latest).
- Authentication for the update endpoint, e-mail alerts for upcoming due dates.
- Sorting / filtering on the dashboard, "due soon" warning band.
- Docker image and CI pipeline.

## 11. Known Notes

- `pytest` may print a deprecation warning about `httpx` from Starlette's test client.
  It is harmless and does not affect the results.
