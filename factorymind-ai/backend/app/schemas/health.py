from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response model for system health check."""

    status: str
    app_name: str
    environment: str
    database_status: str
    database_dialect: str
    dataset_present: bool
    timestamp: datetime
