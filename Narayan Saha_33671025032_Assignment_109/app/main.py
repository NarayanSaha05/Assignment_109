"""FastAPI application: REST API plus static dashboard hosting."""

import logging
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import database, services
from app.models import MachineOut, MaintenanceUpdateRequest, MaintenanceUpdateResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("mms")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.init_db()
    logger.info("Application started")
    yield


app = FastAPI(
    title="Machine Maintenance Scheduler",
    description="Assignment 109 - tracks periodic machine servicing and flags overdue machines.",
    version="1.0.0",
    lifespan=lifespan,
)


def get_today() -> date:
    """Dependency returning today's date (overridable in tests)."""
    return date.today()


# ---------------------------------------------------------------- security ---
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Swagger UI (/docs, /redoc) loads assets from a CDN, so the strict CSP
    # is applied to every other path only.
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'"
        )
    return response


# ---------------------------------------------------------- error handling ---
@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    details = [
        {
            # loc looks like ("body", "id"); numeric parts (JSON decode offsets) are noise.
            "field": ".".join(str(p) for p in err["loc"] if p != "body" and not isinstance(p, int))
            or "body",
            "message": err["msg"],
        }
        for err in exc.errors()
    ]
    logger.warning("Validation failed: %s", details)
    return JSONResponse(
        status_code=422,
        content={"success": False, "error": "Validation failed", "details": details},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": exc.detail},
    )


@app.exception_handler(sqlite3.Error)
async def database_error_handler(_: Request, exc: sqlite3.Error):
    logger.exception("Database error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "A database error occurred."},
    )


# --------------------------------------------------------------------- API ---
@app.get("/api/machines", response_model=list[MachineOut], tags=["Machines"])
def list_machines(today: date = Depends(get_today)):
    """Return every machine with its next due date and OVERDUE / ON TRACK status."""
    machines = [services.build_machine_view(row, today) for row in database.get_all_machines()]
    logger.info("GET /api/machines -> %d machines", len(machines))
    return machines


@app.post(
    "/api/maintenance-update",
    response_model=MaintenanceUpdateResponse,
    tags=["Machines"],
)
def update_maintenance(payload: MaintenanceUpdateRequest, today: date = Depends(get_today)):
    """Log a completed service by updating a machine's last maintenance date."""
    try:
        new_date = services.validate_maintenance_date(payload.last_maintenance_date, today)
    except ValueError as exc:
        logger.warning("Rejected update for machine %s: %s", payload.id, exc)
        raise HTTPException(status_code=422, detail=str(exc))

    if not database.update_last_maintenance_date(payload.id, new_date.isoformat()):
        logger.warning("Update requested for unknown machine id %s", payload.id)
        raise HTTPException(status_code=404, detail=f"Machine with id {payload.id} not found.")

    machine = services.build_machine_view(database.get_machine(payload.id), today)
    logger.info("Machine %s maintenance date set to %s", payload.id, new_date)
    return {
        "success": True,
        "message": f"Maintenance recorded for {machine['machine_name']}.",
        "machine": machine,
    }


# ---------------------------------------------------------------- frontend ---
@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
