from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional

class LayoutRegion(BaseModel):
    """A detected content region in the document."""
    region_type: str  # header, paragraph, list, table
    text: str
    page: int
    bbox: Optional[dict] = None  # x0, y0, x1, y1
    confidence: float = 1.0

class PageContent(BaseModel):
    """Content of a single page."""
    page_number: int
    text: str
    char_count: int = 0
    has_images: bool = False
    ocr_applied: bool = False

class ParseResult(BaseModel):
    """Result from a document parser."""
    text: str
    pages: list[PageContent] = Field(default_factory=list)
    parser_name: str
    confidence: float = 1.0
    ocr_used: bool = False
    ocr_engine: Optional[str] = None
    page_count: int = 0
    layout_regions: list[LayoutRegion] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

class BaseParser(ABC):
    """Abstract base class for document parsers."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        ...
    
    @abstractmethod
    def parse(self, file_path: Path, mime_type: str) -> ParseResult:
        ...
    
    @abstractmethod
    def supports(self, mime_type: str) -> bool:
        ...
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this parser's dependencies are installed."""
        ...
