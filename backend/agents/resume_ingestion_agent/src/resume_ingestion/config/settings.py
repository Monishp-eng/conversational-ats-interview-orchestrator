from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class ParserSettings(BaseModel):
    docling_enabled: bool = True
    pymupdf_enabled: bool = True
    min_text_confidence: float = 0.5
    min_text_length: int = 50

class OcrSettings(BaseModel):
    enabled: bool = True
    tesseract_cmd: str = "tesseract"
    tesseract_lang: str = "eng"
    tesseract_psm: int = 3
    min_text_threshold: int = 50
    images_dpi: int = 300

class UploadSettings(BaseModel):
    max_file_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    allowed_mime_types: list[str] = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]
    duplicate_cache_size: int = 1000

class LlmSettings(BaseModel):
    enabled: bool = False
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    api_key: str = ""
    base_url: str = ""
    timeout_seconds: int = 30
    max_retries: int = 2

class ModelServerSettings(BaseModel):
    """Remote Linux GPU inference server configuration."""
    url: str = "http://localhost:8080"
    timeout_seconds: int = 60
    max_retries: int = 3
    retry_backoff_seconds: float = 1.5
    api_key: str = ""
    health_path: str = "/health"
    inference_path: str = "/v1/chat/completions"
    # OpenAI-compatible model name served on the GPU server
    model_name: str = "llama3"

class ATSSettings(BaseModel):
    """ATS scoring and routing configuration."""
    acceptance_threshold: float = 60.0
    max_score: float = 100.0
    # Section weights for composite ATS score
    skills_weight: float = 0.40
    experience_weight: float = 0.30
    education_weight: float = 0.20
    other_weight: float = 0.10

class ObservabilitySettings(BaseModel):
    log_level: str = "INFO"
    log_json: bool = True
    otel_enabled: bool = False
    otel_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "resume-ingestion-agent"
    prometheus_enabled: bool = True

class Settings(BaseSettings):
    app_name: str = "M2 Resume Screening Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "production"
    host: str = "0.0.0.0"
    port: int = 8000

    parser: ParserSettings = ParserSettings()
    ocr: OcrSettings = OcrSettings()
    upload: UploadSettings = UploadSettings()
    llm: LlmSettings = LlmSettings()
    model_server: ModelServerSettings = ModelServerSettings()
    ats: ATSSettings = ATSSettings()
    observability: ObservabilitySettings = ObservabilitySettings()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="RESUME_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

@lru_cache
def get_settings() -> Settings:
    return Settings()
