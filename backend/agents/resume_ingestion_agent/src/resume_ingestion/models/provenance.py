from pydantic import BaseModel
from typing import Optional

class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float
    page: int

class FieldProvenance(BaseModel):
    """Tracks the source of each extracted field."""
    page: Optional[int] = None
    section: Optional[str] = None
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    bbox: Optional[BoundingBox] = None
    parser_used: str = "unknown"
    ocr_used: bool = False
    extraction_method: str = "unknown"  # regex, pattern, heuristic, llm
