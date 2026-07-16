from pydantic_settings import SettingsConfigDict
from pydantic import Field
from backend.shared.config import SharedSettings

class RAGSettings(SharedSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Milvus DB Settings
    MILVUS_HOST: str = Field(default="10.11.58.35", description="Milvus DB Server Host")
    MILVUS_PORT: int = Field(default=19530, description="Milvus DB Server Port")
    MILVUS_COLLECTION_NAME: str = Field(default="interview_knowledge", description="Milvus collection name")

    # Local RAG Service Settings
    RAG_PORT: int = Field(default=8040, description="Local running port for RAG agent")
    EMBEDDING_MODEL_NAME: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", description="Embedding model name")
    RERANKER_MODEL_NAME: str = Field(default="BAAI/bge-reranker-base", description="Cross-Encoder reranker model")
    OVERFETCH_MULTIPLIER: int = Field(default=3, description="Over-fetch factor for hybrid search before reranking")

# Singleton instance of settings
rag_settings = RAGSettings()
