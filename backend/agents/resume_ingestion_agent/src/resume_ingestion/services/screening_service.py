"""
Screening service - orchestrates the full resume screening pipeline:
parse -> extract structure -> run quality/grammar/readability -> call ATS service -> route candidate.
"""
from __future__ import annotations

import time
import uuid
import structlog
from pathlib import Path
from typing import Optional
from PIL import Image

from fastapi.concurrency import run_in_threadpool
from resume_ingestion.config.settings import Settings
from resume_ingestion.models.candidate_profile import DocumentMetadata
from resume_ingestion.models.screening import (
    ScreenRequest,
    ScreenResponse,
    DocumentQuality,
    DocumentQualityMetrics,
    ATSScore,
    GapAnalysis,
    RoutingDecision as LegacyRoutingDecision,
    ResumeQualityAnalysis,
    QualityCategoryScores,
    GrammarAnalysis,
    ReadabilityAnalysis,
    ReadabilityMetrics,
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
        
        self.quality_analyzer = QualityAnalyzer(settings)
        self.grammar_analyzer = GrammarAnalyzer(settings)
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

        try:
            # Step 1: Validate file
            t_val_start = time.time()
            mime_type = await run_in_threadpool(self.validator.validate_file, file_path)
            file_hash = await run_in_threadpool(self.validator.get_file_hash, file_path)
            validation_duration = (time.time() - t_val_start) * 1000

            if self.validator.is_duplicate(file_hash):
                warnings.append("This file has been processed recently. Results may be cached.")

            # Document Quality Analysis
            doc_quality = self._get_document_quality(file_path, mime_type)
            warnings.extend(doc_quality.metrics.warnings)

            # Step 2: Parse raw text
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

            # Deterministic Analyzers: Quality, Grammar, Readability
            t_qual_start = time.time()
            quality_res = self.quality_analyzer.analyze(profile, resume_text)
            quality_duration = (time.time() - t_qual_start) * 1000

            t_gram_start = time.time()
            grammar_res = self.grammar_analyzer.analyze(resume_text)
            grammar_duration = (time.time() - t_gram_start) * 1000

            t_read_start = time.time()
            readability_res = self.readability_analyzer.analyze(resume_text)
            readability_duration = (time.time() - t_read_start) * 1000

            # Step 4: ATS Scoring & JD Matching
            logger.info("ats_scoring_initiated", jd_length=len(req.jd_text))
            t_ats_start = time.time()
            ats_score, gap_analysis, routing = await self.ats_service.score(
                profile=profile,
                resume_text=resume_text,
                jd_text=req.jd_text,
            )
            ats_duration = (time.time() - t_ats_start) * 1000

            detailed_scoring = ats_score.detailed_scoring
            job_match = ats_score.job_match_details

            # Construct Pydantic Analysis models
            q_scores = quality_res["category_scores"]
            q_cat_scores = QualityCategoryScores(
                formatting_consistency=q_scores["formatting_consistency"],
                section_organization=q_scores["section_organization"],
                contact_info_completeness=q_scores["contact_info_completeness"],
                education_completeness=q_scores["education_completeness"],
                experience_completeness=q_scores["experience_completeness"],
                skills_coverage=q_scores["skills_coverage"],
                project_quality=q_scores["project_quality"],
                achievement_visibility=q_scores["achievement_visibility"],
                resume_structure=q_scores["resume_structure"],
                overall_presentation=q_scores["overall_presentation"]
            )
            resume_quality_obj = ResumeQualityAnalysis(
                overall_score=quality_res["overall_score"],
                category_scores=q_cat_scores,
                weighted_breakdown=quality_res["weighted_breakdown"]
            )

            grammar_obj = GrammarAnalysis(
                grammar_score=grammar_res["grammar_score"],
                issue_count=grammar_res["issue_count"],
                confidence=grammar_res["confidence"]
            )

            r_metrics = readability_res["metrics"]
            readability_metrics_obj = ReadabilityMetrics(
                flesch_reading_ease=r_metrics["flesch_reading_ease"],
                avg_sentence_length_words=r_metrics["avg_sentence_length_words"],
                paragraph_count=r_metrics["paragraph_count"],
                avg_paragraph_length_sentences=r_metrics["avg_paragraph_length_sentences"],
                bullet_consistency_ratio=r_metrics["bullet_consistency_ratio"],
                text_density_char_per_page=r_metrics["text_density_char_per_page"]
            )
            readability_obj = ReadabilityAnalysis(
                readability_score=readability_res["readability_score"],
                metrics=readability_metrics_obj,
                confidence=readability_res["confidence"]
            )

            sg_data = getattr(ats_score, "skill_gap", {})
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
            
            logger.info("screening_completed", 
                routing_status=routing.status.value, 
                ats_score=ats_score.overall, 
                duration_ms=round(overall_duration, 2)
            )
            logger.info("screening_observability_latencies",
                validation_ms=round(validation_duration, 2),
                parsing_ms=round(parsing_duration, 2),
                extraction_ms=round(extraction_duration, 2),
                quality_ms=round(quality_duration, 2),
                grammar_ms=round(grammar_duration, 2),
                readability_ms=round(readability_duration, 2),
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
                overall_resume_score=quality_res["overall_score"],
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
