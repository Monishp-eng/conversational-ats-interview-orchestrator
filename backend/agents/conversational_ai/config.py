from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConversationalAISettings(BaseSettings):
    """Local settings for the conversational interview agent."""

    model_config = SettingsConfigDict(
        env_file=[".env", str(Path(__file__).resolve().parent / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PORT: int = Field(default=8060, description="Local HTTP server port")
    HOST: str = Field(default="0.0.0.0", description="Local HTTP server host")

    DATABASE_URL: str = Field(
        default="******localhost:5432/hr_db",
        description="PostgreSQL database connection URL",
    )
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )

    MODEL_SERVER_URL: str = Field(
        default="http://localhost:11434",
        description="Remote Linux LLM server URL",
    )
    MODEL_NAME: str = Field(
        default="interview-qwen3.5-9b",
        description="Ollama model name",
    )
    WHISPER_SERVER_URL: str = Field(
        default="http://10.11.58.35:9000",
        description="Remote Whisper transcription server URL",
    )

    GROQ_API_KEY: str = Field(default="", description="Groq Cloud API Key")
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API Key")
    DEFAULT_LLM_PROVIDER: str = Field(default="local", description="Active LLM provider: local, groq, or gemini")

    ELEVENLABS_API_KEY: str = Field(default="", description="ElevenLabs API key")
    TTS_PROVIDER: str = Field(default="elevenlabs", description="Text-to-speech provider")

    LOG_LEVEL: str = Field(default="INFO", description="Logging level")


settings = ConversationalAISettings()
