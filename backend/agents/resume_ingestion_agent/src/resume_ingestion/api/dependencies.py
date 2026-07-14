"""
Application dependency providers.
Services are singletons — constructed once at startup, shared across requests.
"""
from __future__ import annotations

from typing import Optional
from pathlib import Path

import structlog
from fastapi import Request

from resume_ingestion.config.settings import Settings, get_settings
from resume_ingestion.services.ingestion_service import IngestionService
from resume_ingestion.services.screening_service import ScreeningService

logger = structlog.get_logger()

_RESOURCES_DIR = Path(__file__).parent.parent.parent.parent / "data"


def get_ingestion_service(request: Request) -> IngestionService:
    """FastAPI dependency: returns the singleton IngestionService."""
    return request.app.state.ingestion_service


def get_screening_service(request: Request) -> ScreeningService:
    """FastAPI dependency: returns the singleton ScreeningService."""
    return request.app.state.screening_service
