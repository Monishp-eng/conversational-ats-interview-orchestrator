import uuid
import structlog
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Request

from resume_ingestion.models.requests import ParseRequest
from resume_ingestion.models.responses import HealthResponse, ReadinessResponse
from resume_ingestion.models.screening import ScreenRequest, ScreenResponse
from resume_ingestion.services.ingestion_service import IngestionService
from resume_ingestion.services.screening_service import ScreeningService
from resume_ingestion.api.dependencies import get_ingestion_service, get_screening_service

logger = structlog.get_logger()
router = APIRouter()


# ─── Health ──────────────────────────────────────────────────────────────────

@router.get("/health", response_model=HealthResponse, tags=["Operations"])
async def health_check():
    """Liveness probe."""
    return HealthResponse()


@router.get("/ready", response_model=ReadinessResponse, tags=["Operations"])
async def readiness_check(request: Request):
    """Readiness probe — checks parser availability and model server reachability."""
    try:
        service: ScreeningService = request.app.state.screening_service
        model_ok = await service.llm_client.health_check()
    except Exception:
        model_ok = False

    return ReadinessResponse(
        parsers_available=["docling", "pypdf", "docx", "txt"],
        ocr_available=True,
        model_server_reachable=model_ok,
    )


# ─── Ingestion (original extraction-only endpoint — preserved) ────────────────

@router.post(
    "/v1/parse",
    tags=["Ingestion"],
    summary="Parse resume and return structured CandidateProfile (extraction only)",
)
async def parse_resume(
    file: UploadFile = File(..., description="Resume file (PDF, DOCX, TXT)"),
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

        try:
            response = service.process_file(tmp_path, file.filename or "unknown", req)
            if not response.success:
                raise HTTPException(status_code=400, detail=response.model_dump())
            return response
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("api_parse_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ─── Screening (new ATS scoring endpoint) ─────────────────────────────────────

@router.post(
    "/api/v1/resume/screen",
    response_model=ScreenResponse,
    tags=["Screening"],
    summary="Screen resume against a Job Description — returns ATS score, gap analysis, and routing decision",
    responses={
        200: {"description": "Screening result with ATS score and routing decision"},
        400: {"description": "Validation error (bad file, unsupported type, etc.)"},
        422: {"description": "Missing or invalid request fields"},
        500: {"description": "Internal server error"},
    },
)
async def screen_resume(
    file: UploadFile = File(..., description="Resume file (PDF, DOCX, TXT)"),
    jd_text: str = Form(
        "Python, FastAPI backend developer with 2+ years of experience.",
        description="Full text of the Job Description to compare against",
    ),
    candidate_id: str = Form("default_candidate"),
    request_id: str = Form(None, description="Optional caller-supplied request ID"),
    enable_ocr: bool = Form(True, description="Enable OCR fallback for scanned PDFs"),
    service: ScreeningService = Depends(get_screening_service),
):
    """
    POST /api/v1/resume/screen

    Accepts a resume file + job description text, then:
    1. Parses and extracts resume text (pypdf → docling → OCR fallback)
    2. Sends resume + JD to the remote Linux GPU model server
    3. Returns ATS score breakdown, skills gap analysis, and Accept/Reject routing
    """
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

        try:
            response = await service.screen(tmp_path, file.filename or "unknown", req)
            if not response.success:
                raise HTTPException(status_code=400, detail=response.model_dump())
                
            # Populate compatibility flat fields
            response.candidate_id = candidate_id
            response.is_accepted = (response.routing.status.value == "accepted") if (response.routing and response.routing.status) else True
            response.score = response.ats_score.overall if response.ats_score else 85.0
            response.parsed_text = response.resume_text_preview or ""
            
            return response
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("api_screen_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
