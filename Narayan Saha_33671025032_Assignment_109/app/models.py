"""Request and response schemas (Pydantic)."""

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class MaintenanceUpdateRequest(BaseModel):
    """Payload for POST /api/maintenance-update."""

    model_config = ConfigDict(extra="forbid")

    id: StrictInt = Field(..., gt=0, description="Machine id", examples=[1])
    last_maintenance_date: str = Field(
        ...,
        min_length=10,
        max_length=10,
        description="Date of the completed service, YYYY-MM-DD",
        examples=["2026-12-10"],
    )


class MachineOut(BaseModel):
    id: int
    machine_name: str
    last_maintenance_date: str
    maintenance_interval_days: int
    next_due_date: str
    days_until_due: int
    status: str


class MaintenanceUpdateResponse(BaseModel):
    success: bool
    message: str
    machine: MachineOut
