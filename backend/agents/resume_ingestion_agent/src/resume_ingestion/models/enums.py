"""Enumerations for the resume ingestion models."""

from enum import StrEnum


class DocumentFormat(StrEnum):
    """Supported document formats."""

    PDF = "pdf"
    DOCX = "docx"
    DOC = "doc"
    TXT = "txt"
    RTF = "rtf"
    HTML = "html"
    IMAGE = "image"
    UNKNOWN = "unknown"


class ExtractionMethod(StrEnum):
    """Methods used to extract a field value."""

    REGEX = "regex"
    PATTERN = "pattern"
    HEURISTIC = "heuristic"
    NLP = "nlp"
    OCR = "ocr"
    MANUAL = "manual"


class ProficiencyLevel(StrEnum):
    """Language proficiency levels."""

    NATIVE = "native"
    FLUENT = "fluent"
    PROFESSIONAL = "professional"
    INTERMEDIATE = "intermediate"
    BASIC = "basic"
    UNKNOWN = "unknown"


class SkillCategory(StrEnum):
    """Categories for classifying skills."""

    TECHNICAL = "technical"
    TOOLS = "tools"
    FRAMEWORKS = "frameworks"
    LANGUAGES = "languages"
    DATABASES = "databases"
    CLOUD = "cloud"
    OTHER = "other"
