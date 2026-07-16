import time
import structlog
from pathlib import Path
from typing import Optional

from resume_ingestion.config.settings import Settings
from resume_ingestion.models.requests import ParseRequest
from resume_ingestion.models.responses import ParseResponse, ErrorResponse
from resume_ingestion.models.candidate_profile import DocumentMetadata
from resume_ingestion.models.quality_report import QualityReport

from resume_ingestion.services.file_validator import FileValidator, FileValidationError
from resume_ingestion.parsers.orchestrator import ParserOrchestrator
from resume_ingestion.extraction.profile_assembler import ProfileAssembler
from resume_ingestion.normalization.canonicalizer import Canonicalizer
from resume_ingestion.normalization.date_normalizer import DateNormalizer
from resume_ingestion.validation.quality_checker import QualityChecker
from resume_ingestion.confidence.scorer import ConfidenceScorer
from resume_ingestion.observability.metrics import UPLOAD_COUNT, PARSE_DURATION, ACTIVE_REQUESTS

logger = structlog.get_logger()

class IngestionService:
    def __init__(self, settings: Settings, resources_dir: Optional[Path] = None):
        self.settings = settings
        self.validator = FileValidator(settings)
        self.parser_orchestrator = ParserOrchestrator(settings)
        self.assembler = ProfileAssembler(settings, resources_dir)
        self.canonicalizer = Canonicalizer(resources_dir)
        self.date_normalizer = DateNormalizer()
        self.quality_checker = QualityChecker()
        self.scorer = ConfidenceScorer()

    def process_file(self, file_path: Path, filename: str, req: ParseRequest) -> ParseResponse:
        ACTIVE_REQUESTS.inc()
        start_time = time.time()
        
        try:
            # 1. Validation
            mime_type = self.validator.validate_file(file_path)
            file_hash = self.validator.get_file_hash(file_path)
            file_size = file_path.stat().st_size
            
            UPLOAD_COUNT.labels(status="received", mime_type=mime_type).inc()
            logger.info("processing_started", file=filename, mime_type=mime_type, hash=file_hash)
            
            metadata = DocumentMetadata(
                original_filename=filename,
                mime_type=mime_type,
                file_size_bytes=file_size,
                file_hash=file_hash
            )
            
            # 2. Parsing
            with PARSE_DURATION.labels(parser="orchestrator").time():
                parse_result = self.parser_orchestrator.parse(file_path, mime_type)
                
            if not parse_result.text.strip():
                raise ValueError("No text could be extracted from the document")
                
            metadata.page_count = parse_result.page_count
                
            # 3. Extraction
            profile = self.assembler.assemble(parse_result, metadata)
            
            # 4. Normalization
            profile = self.canonicalizer.normalize(profile)
            profile = self.date_normalizer.normalize(profile)
            
            # 5. Validation & Quality
            report = QualityReport(
                processing_duration_ms=(time.time() - start_time) * 1000,
                parser_selected=parse_result.parser_name,
                ocr_used=parse_result.ocr_used,
                ocr_engine=parse_result.ocr_engine,
                pages_processed=parse_result.page_count
            )
            report = self.quality_checker.check(profile, report)
            
            # 6. Confidence Scoring
            profile = self.scorer.score(profile)
            
            UPLOAD_COUNT.labels(status="success", mime_type=mime_type).inc()
            logger.info("processing_completed", file=filename, confidence=profile.confidence.overall)
            
            return ParseResponse(
                success=True,
                request_id=req.request_id,
                profile=profile,
                quality_report=report,
                errors=parse_result.warnings
            )
            
        except FileValidationError as e:
            UPLOAD_COUNT.labels(status="error", mime_type="unknown").inc()
            logger.warning("processing_validation_failed", file=filename, error=str(e))
            return ErrorResponse(
                success=False,
                error=str(e),
                request_id=req.request_id
            )
        except Exception as e:
            UPLOAD_COUNT.labels(status="error", mime_type="unknown").inc()
            logger.exception("processing_failed", file=filename, error=str(e))
            return ErrorResponse(
                success=False,
                error=str(e),
                request_id=req.request_id
            )
        finally:
            ACTIVE_REQUESTS.dec()
