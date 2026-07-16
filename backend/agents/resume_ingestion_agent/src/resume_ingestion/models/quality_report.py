from pydantic import BaseModel, Field
from typing import Optional

class ValidationWarning(BaseModel):
    field: str
    message: str
    severity: str = "warning"  # warning, error, info

class QualityReport(BaseModel):
    processing_duration_ms: float = 0.0
    parser_selected: str = "unknown"
    ocr_used: bool = False
    ocr_engine: Optional[str] = None
    pages_processed: int = 0
    sections_detected: list[str] = Field(default_factory=list)
    sections_missing: list[str] = Field(default_factory=list)
    extraction_completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    validation_warnings: list[ValidationWarning] = Field(default_factory=list)
    field_extraction_summary: dict[str, str] = Field(default_factory=dict)
