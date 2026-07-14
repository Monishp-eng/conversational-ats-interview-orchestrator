from pydantic import BaseModel, Field

class ExtractionConfidence(BaseModel):
    """Confidence scores at field, section, and overall levels."""
    overall: float = Field(default=0.0, ge=0.0, le=1.0)
    per_field: dict[str, float] = Field(default_factory=dict)
    per_section: dict[str, float] = Field(default_factory=dict)
