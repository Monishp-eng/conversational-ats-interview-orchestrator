"""
FastAPI routing handlers.
"""
import os
import stat
import uuid
import structlog
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

from resume_ingestion.models.requests import ParseRequest
from resume_ingestion.models.responses import HealthResponse, ReadinessResponse
from resume_ingestion.models.screening import ScreenRequest, ScreenResponse, ErrorDetail
from resume_ingestion.services.ingestion_service import IngestionService
from resume_ingestion.services.screening_service import ScreeningService
from resume_ingestion.api.dependencies import get_ingestion_service, get_screening_service
from resume_ingestion.services.file_validator import FileValidationError
from resume_ingestion.services.model_client import ModelServerError, ModelServerTimeoutError

logger = structlog.get_logger()
router = APIRouter()


# --- Health ---

@router.get("/health", response_model=HealthResponse, tags=["Operations"])
async def health_check():
    """Liveness probe."""
    return HealthResponse()


@router.get("/ready", response_model=ReadinessResponse, tags=["Operations"])
async def readiness_check(request: Request):
    """Readiness probe - checks parser availability and model server reachability."""
    try:
        service: ScreeningService = request.app.state.screening_service
        model_ok = await service.model_client.health_check() if service.model_client else False
    except Exception:
        model_ok = False

    return ReadinessResponse(
        parsers_available=["docling", "pymupdf", "docx", "txt", "tesseract"],
        ocr_available=True,
        model_server_reachable=model_ok,
    )


# --- Ingestion (preserved) ---

@router.post(
    "/v1/parse",
    tags=["Ingestion"],
    summary="Parse resume and return structured CandidateProfile (extraction only)",
)
@limiter.limit("10/minute")
async def parse_resume(
    request: Request,
    file: UploadFile = File(..., description="Resume file (PDF, JPEG, PNG)"),
    request_id: str = Form(None),
    enable_ocr: bool = Form(True),
    enable_llm_fallback: bool = Form(False),
    service: IngestionService = Depends(get_ingestion_service),
):
    req_id = request_id or str(uuid.uuid4())
    structlog.contextvars.bind_contextvars(request_id=req_id)
    logger.info("parse_request_received", filename=file.filename)

    req = ParseRequest(
        request_id=req_id,
        enable_ocr=enable_ocr,
        enable_llm_fallback=enable_llm_fallback,
    )

    try:
        suffix = Path(file.filename).suffix if file.filename else ""
        with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)

        os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)

        try:
            from fastapi.concurrency import run_in_threadpool
            response = await run_in_threadpool(service.process_file, tmp_path, file.filename or "unknown", req)
            if not response.success:
                raise HTTPException(status_code=400, detail=response.model_dump())
            return response
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    except HTTPException:
        raise
    except FileValidationError as e:
        logger.warning("api_parse_validation_failed", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("api_parse_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# --- Screening (ATS scoring endpoint) ---

@router.post(
    "/api/v1/resume/screen",
    response_model=ScreenResponse,
    tags=["Screening"],
    summary="Screen resume against a Job Description - returns ATS score, gap analysis, and routing decision",
    responses={
        200: {"description": "Screening result with ATS score and routing decision"},
        400: {"description": "Validation error (bad file, unsupported type, etc.)"},
        422: {"description": "Missing or invalid request fields"},
        500: {"description": "Internal server error"},
    },
)
@limiter.limit("10/minute")
async def screen_resume(
    request: Request,
    file: UploadFile = File(..., description="Resume file (PDF, JPEG, PNG)"),
    jd_text: str = Form(
        ...,
        min_length=10,
        description="Full text of the Job Description to compare against",
    ),
    request_id: str = Form(None, description="Optional caller-supplied request ID"),
    enable_ocr: bool = Form(True, description="Enable OCR fallback for scanned PDFs"),
    service: ScreeningService = Depends(get_screening_service),
):
    req_id = request_id or str(uuid.uuid4())
    structlog.contextvars.bind_contextvars(request_id=req_id)
    logger.info("screen_request_received", filename=file.filename)

    req = ScreenRequest(
        request_id=req_id,
        jd_text=jd_text,
        enable_ocr=enable_ocr,
    )

    try:
        suffix = Path(file.filename).suffix if file.filename else ""
        with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)

        os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)

        try:
            response = await service.screen(tmp_path, file.filename or "unknown", req)
            
            if not response.success:
                err_msg = response.errors[0] if response.errors else "Unknown screening error"
                
                code = "PARSER_FAILURE"
                severity = "CRITICAL"
                action = "Please re-upload a valid resume."
                retry = False
                
                if "password" in err_msg.lower() or "encrypt" in err_msg.lower():
                    code = "UNREADABLE_PDF"
                    action = "Please remove password protection from the PDF and upload again."
                elif "resolution" in err_msg.lower() or "too low" in err_msg.lower():
                    code = "LOW_RESOLUTION"
                    action = "Please upload a higher-resolution image of the resume."
                elif "unsupported file type" in err_msg.lower() or "unsupported format" in err_msg.lower():
                    code = "UNSUPPORTED_FORMAT"
                    action = "Please upload a valid PDF, JPEG, or PNG."
                elif "corrupted" in err_msg.lower():
                    code = "CORRUPTED_FILE"
                    action = "Please save the file again and upload a clean copy."
                elif "empty" in err_msg.lower() or "0 bytes" in err_msg.lower():
                    code = "EMPTY_RESUME"
                    action = "Please ensure the file contains valid text or image content."

                response.error_details = ErrorDetail(
                    code=code,
                    severity=severity,
                    description=err_msg,
                    recommended_action=action,
                    retryable=retry,
                    support_reference=f"ERR-{uuid.uuid4().hex[:6].upper()}"
                )
                raise HTTPException(status_code=400, detail=response.model_dump())
                
            return response
            
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    except HTTPException:
        raise
        
    except FileValidationError as exc:
        logger.warning("api_screen_file_validation_failed", error=str(exc))
        err_res = ScreenResponse(
            success=False,
            request_id=req_id,
            errors=[str(exc)],
            error_details=ErrorDetail(
                code=exc.code,
                severity=exc.severity,
                description=exc.description,
                recommended_action=exc.recommended_action,
                retryable=exc.retryable,
                support_reference=f"ERR-{uuid.uuid4().hex[:6].upper()}"
            )
        )
        raise HTTPException(status_code=400, detail=err_res.model_dump())

    except ModelServerTimeoutError as exc:
        logger.error("api_model_server_timeout", error=str(exc))
        err_res = ScreenResponse(
            success=False,
            request_id=req_id,
            errors=[str(exc)],
            error_details=ErrorDetail(
                code="MODEL_SERVER_TIMEOUT",
                severity="CRITICAL",
                description="The remote model server timed out during evaluation.",
                recommended_action="Please retry after a moment. If this error persists, contact engineering.",
                retryable=True,
                support_reference=f"ERR-{uuid.uuid4().hex[:6].upper()}"
            )
        )
        raise HTTPException(status_code=504, detail=err_res.model_dump())

    except ModelServerError as exc:
        logger.error("api_model_server_error", error=str(exc))
        err_res = ScreenResponse(
            success=False,
            request_id=req_id,
            errors=[str(exc)],
            error_details=ErrorDetail(
                code="MODEL_SERVER_ERROR",
                severity="CRITICAL",
                description=f"The remote model server returned an error: {str(exc)}",
                recommended_action="Please check system configuration or try again.",
                retryable=True,
                support_reference=f"ERR-{uuid.uuid4().hex[:6].upper()}"
            )
        )
        raise HTTPException(status_code=502, detail=err_res.model_dump())

    except Exception as exc:
        logger.exception("api_screen_failed", error=str(exc))
        err_res = ScreenResponse(
            success=False,
            request_id=req_id,
            errors=[str(exc)],
            error_details=ErrorDetail(
                code="SYSTEM_ERROR",
                severity="CRITICAL",
                description=f"Internal screening server failure: {str(exc)}",
                recommended_action="Please retry the upload. If the issue persists, contact engineering.",
                retryable=True,
                support_reference=f"ERR-{uuid.uuid4().hex[:6].upper()}"
            )
        )
        raise HTTPException(status_code=500, detail=err_res.model_dump())
