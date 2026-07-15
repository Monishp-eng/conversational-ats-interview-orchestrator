import structlog
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from prometheus_client import make_asgi_app

from resume_ingestion.config.settings import get_settings
from resume_ingestion.observability.logging import setup_logging
from resume_ingestion.observability.tracing import setup_tracing
from resume_ingestion.api.routes import router
from resume_ingestion.api.middleware import logging_middleware
from resume_ingestion.api.errors import global_exception_handler
from resume_ingestion.services.ingestion_service import IngestionService
from resume_ingestion.services.screening_service import ScreeningService

_RESOURCES_DIR = Path(__file__).parent.parent.parent / "data"
_FRONTEND_DIR = Path(__file__).parent.parent.parent / "Frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage singleton service lifecycle — constructed once, shared across requests."""
    settings = app.state.settings
    logger = structlog.get_logger()

    logger.info("services_initializing")
    app.state.ingestion_service = IngestionService(settings, _RESOURCES_DIR)
    app.state.screening_service = ScreeningService(settings, _RESOURCES_DIR)
    logger.info("services_ready")

    yield  # Application runs

    # Cleanup
    logger.info("services_shutting_down")
    await app.state.screening_service.close()
    logger.info("services_closed")


def create_app() -> FastAPI:
    settings = get_settings()

    # Setup Observability first (so all subsequent logs are structured)
    setup_logging(settings)
    setup_tracing(settings)

    logger = structlog.get_logger()
    logger.info("initializing_app", name=settings.app_name, version=settings.app_version)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "M2 Resume Screening Agent — PDF/DOCX ingestion, "
            "structured extraction, ATS scoring via remote LLM, "
            "and Accept/Reject routing."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.state.settings = settings
    app.state.env = settings.environment

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Middleware
    app.middleware("http")(logging_middleware)

    # Exception Handlers
    app.add_exception_handler(Exception, global_exception_handler)

    # Routes
    app.include_router(router)

    # Serve Frontend static files
    if _FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")

    # Prometheus metrics endpoint
    if settings.observability.prometheus_enabled:
        metrics_app = make_asgi_app()
        app.mount("/metrics", metrics_app)

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "resume_ingestion.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
