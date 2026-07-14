import logging
from typing import List
from sentence_transformers import SentenceTransformer
from backend.agents.rag.config import rag_settings

logger = logging.getLogger("rag_agent.embeddings")

_model = None

def get_embedding_model() -> SentenceTransformer:
    """
    Lazy initialization of the SentenceTransformer model.
    Loads it once and reuses the instance.
    """
    global _model
    if _model is None:
        model_name = rag_settings.EMBEDDING_MODEL_NAME
        logger.info(f"Loading embedding model: {model_name}...")
        try:
            _model = SentenceTransformer(model_name)
            logger.info("Embedding model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load embedding model {model_name}: {e}")
            raise e
    return _model

def embed(text: str) -> List[float]:
    """
    Generate embedding vector (384 dimensions) for a single string.
    """
    model = get_embedding_model()
    embedding = model.encode(text)
    return embedding.tolist()

def embed_many(texts: List[str]) -> List[List[float]]:
    """
    Generate embedding vectors for a list of strings in batch.
    """
    if not texts:
        return []
    model = get_embedding_model()
    embeddings = model.encode(texts)
    return [emb.tolist() for emb in embeddings]
