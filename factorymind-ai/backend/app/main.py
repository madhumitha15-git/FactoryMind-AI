from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.websocket.routes import ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    for folder in ("raw", "processed", "uploads", "uploads/knowledge", "vector_store", "models"):
        (settings.DATA_DIR / folder).mkdir(parents=True, exist_ok=True)
    settings.ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.APP_ENV)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    """Create and configure the FactoryMind AI FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        description="Agentic Industrial Intelligence & Predictive Maintenance Platform",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
    app.include_router(ws_router)
    return app


app = create_app()
