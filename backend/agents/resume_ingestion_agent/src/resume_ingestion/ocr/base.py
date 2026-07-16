from abc import ABC, abstractmethod
from pathlib import Path
from pydantic import BaseModel, Field

class OcrResult(BaseModel):
    text: str
    confidence: float = 0.0  # Represents OCR confidence
    average_word_confidence: float = 0.0
    extraction_confidence: float = 0.0
    engine: str = "unknown"
    pages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

class BaseOcr(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...
    
    @abstractmethod
    def extract(self, file_path: Path) -> OcrResult: ...
    
    @abstractmethod
    def is_available(self) -> bool: ...
