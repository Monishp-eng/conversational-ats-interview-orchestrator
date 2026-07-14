import structlog
from fastapi import Request
from fastapi.responses import JSONResponse
from resume_ingestion.models.responses import ErrorResponse

logger = structlog.get_logger()

async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_api_error", error=str(exc), path=request.url.path)
    content = ErrorResponse(
        success=False,
        error="Internal Server Error",
        detail=str(exc) if "development" in getattr(request.app.state, "env", "production") else None
    ).model_dump()
    return JSONResponse(status_code=500, content=content)
