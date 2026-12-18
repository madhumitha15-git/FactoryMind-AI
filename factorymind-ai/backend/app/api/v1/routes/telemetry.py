from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.core.exceptions import AppError
from app.core.security import UserRole
from app.db.session import get_db
from app.models.user import User
from app.services.telemetry_simulator import simulate_telemetry_step

router = APIRouter(
    prefix="/telemetry",
    tags=["Simulated Telemetry"],
    dependencies=[Depends(rate_limit_dependency)],
)


class TelemetrySimulateRequest(BaseModel):
    machine_id: int
    mode: Literal["normal", "high_torque_drift", "thermal_drift"] = "normal"


@router.post("/simulate")
def trigger_simulated_telemetry(
    payload: TelemetrySimulateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger a single explicitly labeled simulated telemetry reading for real-time demo."""
    if current_user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot trigger telemetry simulations.", 403)
    return simulate_telemetry_step(db, payload.machine_id, current_user, mode=payload.mode)
