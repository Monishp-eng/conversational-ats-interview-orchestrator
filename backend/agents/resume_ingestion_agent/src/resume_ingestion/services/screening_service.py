"""
Screening service - orchestrates the full resume screening pipeline:
parse -> extract structure -> call ATS service -> route candidate.
"""
from __future__ import annotations

import time
import uuid
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.config.settings import Settings
from resume_ingestion.models.screening import ScreenRequest, ScreenResponse
from resume_ingestion.services.file_validator import FileValidator
from resume_ingestion.services.ats_service import ATSService
from resume_ingestion.services.model_client import ModelClient
from resume_ingestion.parsers.orchestrator import ParserOrchestrator
from resume_ingestion.extraction.profile_assembler import ProfileAssembler
from resume_ingestion.normalization.canonicalizer import Canonicalizer
from resume_ingestion.models.candidate_profile import DocumentMetadata

logger = structlog.get_logger()

class ScreeningService:
    def __init__(self, settings: Settings, resources_dir: Optional[Path] = None) -> None:
        self.settings = settings
        self.validator = FileValidator(settings)
        self.parser_orchestrator = ParserOrchestrator(settings)
        
        self.model_client = ModelClient(settings.model_server) if settings.llm.enabled else None
        self.canonicalizer = Canonicalizer(resources_dir)
        self.ats_service = ATSService(self.model_client, settings.ats, self.canonicalizer)
        self.profile_assembler = ProfileAssembler(settings, resources_dir)

    async def close(self) -> None:
        if self.model_client:
            await self.model_client.close()

    async def screen(self, file_path: Path, filename: str, req: ScreenRequest) -> ScreenResponse:
        start_time = time.time()
        warnings: list[str] = []
        request_id = req.request_id or str(uuid.uuid4())

        structlog.contextvars.bind_contextvars(request_id=request_id, filename=filename)
        logger.info("screening_started")

        try:
            # Step 1: Validate file
            try:
                mime_type = self.validator.validate_file(file_path)
                file_hash = self.validator.get_file_hash(file_path)
            except ValueError as exc:
                logger.warning("screening_validation_failed", error=str(exc))
                return ScreenResponse(
                    success=False, request_id=request_id, errors=[str(exc)],
                    processing_duration_ms=(time.time() - start_time) * 1000
                )

            if self.validator.is_duplicate(file_hash):
                warnings.append("This file has been processed recently. Results may be cached.")

            # Step 2: Parse raw text
            parse_result = self.parser_orchestrator.parse(file_path, mime_type)
            warnings.extend(parse_result.warnings)

            if not parse_result.text.strip():
                return ScreenResponse(
                    success=False, request_id=request_id,
                    errors=["No text could be extracted from the uploaded file."],
                    processing_duration_ms=(time.time() - start_time) * 1000,
                    warnings=warnings
                )

            resume_text = parse_result.text

            # Step 3: Structured Extraction
            logger.info("structured_extraction_started")
            metadata = DocumentMetadata(
                original_filename=filename,
                mime_type=mime_type,
                file_size_bytes=file_path.stat().st_size if file_path.exists() else 0,
                file_hash=file_hash,
                page_count=parse_result.page_count
            )
            profile = self.profile_assembler.assemble(parse_result, metadata)

            # Step 4: ATS Scoring
            logger.info("ats_scoring_initiated", jd_length=len(req.jd_text))
            ats_score, gap_analysis, routing = await self.ats_service.score(
                profile=profile,
                resume_text=resume_text,
                jd_text=req.jd_text,
            )

            duration_ms = (time.time() - start_time) * 1000
            logger.info("screening_completed", routing_status=routing.status.value, ats_score=ats_score.overall, duration_ms=round(duration_ms, 2))

            return ScreenResponse(
                success=True,
                request_id=request_id,
                candidate_name=profile.personal_info.full_name,
                candidate_email=profile.contact_info.email,
                resume_text_preview=resume_text[:500],
                ats_score=ats_score,
                gap_analysis=gap_analysis,
                routing=routing,
                parser_used=parse_result.parser_name,
                ocr_used=parse_result.ocr_used,
                processing_duration_ms=duration_ms,
                warnings=warnings,
            )

        except Exception as exc:
            logger.exception("screening_pipeline_failed", error=str(exc))
            return ScreenResponse(
                success=False,
                request_id=request_id,
                errors=[f"Screening pipeline error: {str(exc)}"],
                processing_duration_ms=(time.time() - start_time) * 1000,
                warnings=warnings,
            )