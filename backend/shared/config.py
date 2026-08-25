import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class SharedSettings(BaseSettings):
    """
    Central configuration settings loaded from environment variables and .env file.
    This module is imported by all agents to ensure consistent database, redis,
    and remote model endpoints.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    GROQ_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    DEFAULT_LLM_PROVIDER: str = "local"

    # Local Service Ports & Connection URLs
    PORT: int = Field(default=8000, description="Local running port for the FastAPI agent")
    ENVIRONMENT: str = Field(
        default="development",
        description="Environment mode (development/production)"
    )
    DATABASE_URL: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/hr_db",
        description="PostgreSQL Database Connection URL"
    )
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis server URL"
    )

    # Remote Linux Model Serving Endpoints
    MODEL_SERVER_URL: str = Field(
        default="http://localhost:11434",
        description="URL of remote Linux LLM server (e.g. Ollama/vLLM)"
    )
    MODEL_NAME: str = Field(
        default="interview-qwen3.5-9b",
        description="Name of the model to query in Ollama"
    )
    WHISPER_SERVER_URL: str = Field(
        default="http://10.11.58.35:9000",
        description="URL of remote Linux Whisper transcription server"
    )
    OCR_SERVER_URL: str = Field(
        default="http://10.11.58.35:9001",
        description="URL of remote Linux Document parsing/OCR server"
    )

    # Authentication Parameters
    JWT_SECRET: str = Field(
        default="SUPER_SECRET_JWT_KEY_CHANGE_IN_PRODUCTION",
        description="JWT Encryption Key"
    )
    SECRET_KEY: str = Field(
        default="SUPER_SECRET_JWT_KEY_CHANGE_IN_PRODUCTION",
        description="Alias for JWT Encryption Key"
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="JWT Encryption algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=120, description="JWT session token duration in minutes")

    # Email / Notification Configurations
    SMTP_HOST: str = Field(default="smtp.gmail.com", description="SMTP server host")
    SMTP_PORT: int = Field(default=587, description="SMTP server port")
    SMTP_USERNAME: Optional[str] = Field(default=None, description="SMTP authentication username")
    SMTP_PASSWORD: Optional[str] = Field(default=None, description="SMTP authentication password")
    SMTP_FROM_EMAIL: str = Field(default="monishpandian2006@gmail.com", description="Default sender email address")
    RECRUITER_EMAIL: str = Field(default="monishpandian2006@gmail.com", description="Default recruiter scorecard recipient")
    RESEND_API_KEY: Optional[str] = Field(default=None, description="Resend service API Key")

# Singleton instance of settings
settings = SharedSettings()

