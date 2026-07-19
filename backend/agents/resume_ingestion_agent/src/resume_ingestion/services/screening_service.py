"""
Screening service - orchestrates the full resume screening pipeline:
parse -> extract structure -> run quality/grammar/readability -> call ATS service -> route candidate.
"""
from __future__ import annotations

import asyncio
import time
import uuid
import structlog
from pathlib import Path
from typing import Optional
from PIL import Image

from opentelemetry import trace

from fastapi.concurrency import run_in_threadpool
from resume_ingestion.config.settings import Settings
from resume_ingestion.models.candidate_profile import DocumentMetadata
from resume_ingestion.models.screening import (
    ScreenRequest,
    ScreenResponse,
    DocumentQuality,
    DocumentQualityMetrics,
    SkillGapAnalysis,
    ATSScoringResult,
    RoutingOutcome
)
from resume_ingestion.services.file_validator import FileValidator
from resume_ingestion.services.ats_service import ATSService
from resume_ingestion.services.model_client import ModelClient
from resume_ingestion.parsers.orchestrator import ParserOrchestrator
from resume_ingestion.extraction.profile_assembler import ProfileAssembler
from resume_ingestion.normalization.canonicalizer import Canonicalizer
from resume_ingestion.validation.quality_analyzer import QualityAnalyzer
from resume_ingestion.validation.grammar_analyzer import GrammarAnalyzer
from resume_ingestion.validation.readability_analyzer import ReadabilityAnalyzer
from resume_ingestion.observability.metrics import (
    SCREENING_TOTAL, ATS_SCORE_HISTOGRAM, SCREENING_DURATION,
    ACTIVE_REQUESTS, EXTRACTION_CONFIDENCE, OCR_USAGE
)

logger = structlog.get_logger()
tracer = trace.get_tracer("resume_ingestion.screening")

class ScreeningService:
    def __init__(self, settings: Settings, resources_dir: Optional[Path] = None) -> None:
        self.settings = settings
        self.validator = FileValidator(settings)
        self.parser_orchestrator = ParserOrchestrator(settings)
        
        self.model_client = ModelClient(settings.model_server) if settings.llm.enabled else None
        self.canonicalizer = Canonicalizer(resources_dir)
        self.ats_service = ATSService(self.model_client, settings.ats, self.canonicalizer)
        self.profile_assembler = ProfileAssembler(settings, resources_dir)
        
        self.quality_analyzer = QualityAnalyzer(settings)
        self.grammar_analyzer = GrammarAnalyzer(settings, resources_dir)
        self.readability_analyzer = ReadabilityAnalyzer(settings)

    async def close(self) -> None:
        if self.model_client:
            await self.model_client.close()

    def _get_document_quality(self, file_path: Path, mime_type: str) -> DocumentQuality:
        """Evaluate physical image/document properties to score ingestion suitability."""
        if mime_type in ["image/jpeg", "image/png"]:
            try:
                with Image.open(file_path) as img:
                    w, h = img.size
                    dpi_tuple = img.info.get('dpi', (300, 300))
                    dpi = dpi_tuple[0] if isinstance(dpi_tuple, tuple) else dpi_tuple
                    
                    score = 100.0
                    warnings = []
                    if w < 600 or h < 600:
                        score -= 20.0
                        warnings.append("Low image dimensions. Text extraction might be degraded.")
                    if dpi < 150:
                        score -= 20.0
                        warnings.append("Low estimated DPI. OCR processing may suffer.")
                        
                    return DocumentQuality(
                        score=max(0.0, score),
                        metrics=DocumentQualityMetrics(
                            resolution=f"{w}x{h}",
                            dpi=int(dpi),
                            rotation=0.0,
                            skew_angle=0.0,
                            warnings=warnings
                        ),
                        explanation=f"Image document analyzed. Size {w}x{h} with {int(dpi)} DPI."
                    )
            except Exception as e:
                logger.warning("quality_analysis_image_failed", error=str(e))
                
        return DocumentQuality(
            score=100.0,
            metrics=DocumentQualityMetrics(
                resolution="Letter/A4 standard",
                dpi=300,
                rotation=0.0,
                skew_angle=0.0,
                warnings=[]
            ),
            explanation="Vector file detected. Text extraction suitability is optimal."
        )

    def _calculate_completeness(self, profile) -> float:
        """Calculate completeness score based on filled profile elements."""
        score = 0.0
        if profile.personal_info.full_name: score += 20
        if profile.contact_info.email: score += 20
        if profile.contact_info.phone: score += 20
        if profile.skills.technical or profile.skills.soft: score += 20
        if profile.experience: score += 10
        if profile.education: score += 10
        return score

    async def screen(self, file_path: Path, filename: str, req: ScreenRequest) -> ScreenResponse:
        start_time = time.time()
        warnings: list[str] = []
        request_id = req.request_id or str(uuid.uuid4())

        structlog.contextvars.bind_contextvars(request_id=request_id, filename=filename)
        logger.info("screening_started")

        # [Phase 1.4] Track active requests
        ACTIVE_REQUESTS.inc()

        try:
          with tracer.start_as_current_span("screen_resume") as root_span:
            root_span.set_attribute("request_id", request_id)
            root_span.set_attribute("filename", filename)

            # Step 1: Validate file
            with tracer.start_as_current_span("file_validation"):
              t_val_start = time.time()
              mime_type = await run_in_threadpool(self.validator.validate_file, file_path)
              file_hash = await run_in_threadpool(self.validator.get_file_hash, file_path)
              validation_duration = (time.time() - t_val_start) * 1000

            root_span.set_attribute("mime_type", mime_type)

            if self.validator.is_duplicate(file_hash):
                warnings.append("This file has been processed recently. Results may be cached.")

            # Document Quality Analysis
            doc_quality = self._get_document_quality(file_path, mime_type)
            warnings.extend(doc_quality.metrics.warnings)

            # Step 2: Parse raw text
            with tracer.start_as_current_span("document_parsing"):
              t_parse_start = time.time()
              parse_result = await run_in_threadpool(self.parser_orchestrator.parse, file_path, mime_type)
              parsing_duration = (time.time() - t_parse_start) * 1000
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
            with tracer.start_as_current_span("structured_extraction"):
              t_ext_start = time.time()
              metadata = DocumentMetadata(
                  original_filename=filename,
                  mime_type=mime_type,
                  file_size_bytes=file_path.stat().st_size,
                  file_hash=file_hash,
                  processing_duration_ms=0.0
              )
              profile = await run_in_threadpool(self.profile_assembler.assemble, parse_result, metadata)
              extraction_duration = (time.time() - t_ext_start) * 1000

            # Completeness Score
            completeness_score = self._calculate_completeness(profile)

            # [Phase 1.3] Deterministic Analyzers: run in parallel on threadpool
            with tracer.start_as_current_span("quality_analysis"):
              t_analysis_start = time.time()
              quality_res, grammar_res, readability_res = await asyncio.gather(
                  run_in_threadpool(self.quality_analyzer.analyze, profile, resume_text),
                  run_in_threadpool(self.grammar_analyzer.analyze, resume_text),
                  run_in_threadpool(self.readability_analyzer.analyze, resume_text),
              )
              analysis_duration = (time.time() - t_analysis_start) * 1000

            # Step 4: ATS Scoring & JD Matching
            with tracer.start_as_current_span("ats_scoring"):
              logger.info("ats_scoring_initiated", jd_length=len(req.jd_text))
              t_ats_start = time.time()
              ats_score, gap_analysis, routing = await self.ats_service.score(
                  profile=profile,
                  resume_text=resume_text,
                  jd_text=req.jd_text,
                  readability_score=readability_res.readability_score,
                  request_id=request_id,
              )
              ats_duration = (time.time() - t_ats_start) * 1000

            detailed_scoring = ats_score.detailed_scoring
            job_match = ats_score.job_match_details

            # [Phase 3.5] Analyzers return typed Pydantic models directly
            resume_quality_obj = quality_res
            grammar_obj = grammar_res
            readability_obj = readability_res

            sg_data = ats_score.skill_gap or {}
            ats_scoring_obj = ATSScoringResult(
                ats_score=ats_score.overall,
                keyword_match=job_match.keyword_coverage,
                semantic_match=job_match.semantic_similarity * 100.0,
                matching_skills=sg_data.get("matching_skills", []),
                missing_skills=sg_data.get("missing_skills", []),
                critical_skill_gaps=sg_data.get("critical_skill_gaps", []),
                ats_confidence=job_match.confidence_score
            )

            skill_gap_obj = SkillGapAnalysis(
                matching_skills=sg_data.get("matching_skills", []),
                partial_matches=sg_data.get("partial_matches", {}),
                missing_mandatory_skills=sg_data.get("missing_mandatory_skills", []),
                missing_preferred_skills=sg_data.get("missing_preferred_skills", [])
            )

            routing_obj = RoutingOutcome(
                status=routing.status,
                explanation=routing.reason,
                thresholds={
                    "accept_threshold": self.settings.ats.acceptance_threshold,
                    "review_threshold": self.settings.ats.review_threshold,
                    "reject_threshold": self.settings.ats.reject_threshold
                }
            )

            overall_duration = (time.time() - start_time) * 1000

            # [Phase 1.4] Record Prometheus metrics after successful screening
            SCREENING_TOTAL.labels(routing_status=routing.status.value).inc()
            ATS_SCORE_HISTOGRAM.observe(ats_score.overall)
            SCREENING_DURATION.observe(overall_duration / 1000.0)
            EXTRACTION_CONFIDENCE.observe(profile.confidence.overall)
            if parse_result.ocr_used:
                OCR_USAGE.labels(engine=parse_result.ocr_engine or "unknown").inc()
            
            logger.info("screening_completed", 
                routing_status=routing.status.value, 
                ats_score=ats_score.overall, 
                duration_ms=round(overall_duration, 2)
            )
            logger.info("screening_observability_latencies",
                validation_ms=round(validation_duration, 2),
                parsing_ms=round(parsing_duration, 2),
                extraction_ms=round(extraction_duration, 2),
                analysis_ms=round(analysis_duration, 2),
                ats_ms=round(ats_duration, 2),
                overall_ms=round(overall_duration, 2)
            )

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
                parser_version="1.0.0",
                ocr_used=parse_result.ocr_used,
                ocr_confidence=parse_result.confidence,
                parser_confidence=parse_result.confidence,
                document_quality_score=doc_quality.score,
                resume_completeness_score=completeness_score,
                overall_resume_score=quality_res.overall_score,
                warnings=warnings,
                processing_duration_ms=overall_duration,
                document_quality=doc_quality,
                ats_score_details=detailed_scoring,
                job_match_details=job_match,
                
                # New production structured formats
                ats_scoring=ats_scoring_obj,
                resume_quality=resume_quality_obj,
                grammar=grammar_obj,
                readability=readability_obj,
                skill_gap=skill_gap_obj,
                routing_decision=routing_obj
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
        finally:
            # [Phase 1.4] Always decrement active request counter
            ACTIVE_REQUESTS.dec()
