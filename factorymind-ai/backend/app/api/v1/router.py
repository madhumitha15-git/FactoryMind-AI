from fastapi import APIRouter

from app.api.v1.routes import (
    auth,
    copilot,
    factories,
    ingestion,
    investigations,
    knowledge,
    machines,
    maintenance,
    predictions,
    system,
    telemetry,
)

api_v1_router = APIRouter()
api_v1_router.include_router(system.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(factories.router)
api_v1_router.include_router(machines.router)
api_v1_router.include_router(ingestion.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(investigations.router)
api_v1_router.include_router(knowledge.router)
api_v1_router.include_router(copilot.router)
api_v1_router.include_router(maintenance.router)
api_v1_router.include_router(telemetry.router)
