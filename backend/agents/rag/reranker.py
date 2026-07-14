import logging
from typing import List, Tuple
from sentence_transformers import CrossEncoder
from backend.agents.rag.config import rag_settings

logger = logging.getLogger("rag_agent.reranker")

_reranker_model = None


def get_reranker_model() -> CrossEncoder:
    """
    Lazy initialization of the Cross-Encoder reranker model.
    Uses BAAI/bge-reranker-base for production-grade relevance scoring.

    The Cross-Encoder takes (query, document) pairs and returns a relevance
    score, providing more accurate ranking than bi-encoder similarity alone.
    """
    global _reranker_model
    if _reranker_model is None:
        model_name = rag_settings.RERANKER_MODEL_NAME
        logger.info(f"Loading Cross-Encoder reranker model: {model_name}...")
        try:
            _reranker_model = CrossEncoder(model_name, max_length=512)
            logger.info("Cross-Encoder reranker model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load reranker model {model_name}: {e}")
            raise e
    return _reranker_model


def rerank(
    query: str,
    candidates: List[dict],
    top_k: int = 3
) -> List[dict]:
    """
    Rerank candidate chunks using the Cross-Encoder model.

    Takes the query and a list of candidate result dicts (each must have a 'text' key),
    scores each (query, candidate_text) pair with the Cross-Encoder,
    and returns the top_k results sorted by reranker score.

    Args:
        query: The user's search query.
        candidates: List of result dicts, each containing at least a 'text' field.
        top_k: Number of top reranked results to return.

    Returns:
        List of result dicts with added 'reranker_score' field, sorted descending.
    """
    if not candidates:
        return []

    try:
        model = get_reranker_model()

        # Build (query, candidate_text) pairs for scoring
        pairs = [(query, c["text"]) for c in candidates]

        # Cross-Encoder scoring
        scores = model.predict(pairs)

        # Attach reranker scores to candidates
        scored_candidates = []
        for idx, candidate in enumerate(candidates):
            result = dict(candidate)  # shallow copy
            result["reranker_score"] = round(float(scores[idx]), 4)
            scored_candidates.append(result)

        # Sort by reranker score descending
        scored_candidates.sort(key=lambda x: x["reranker_score"], reverse=True)

        logger.info(f"Reranked {len(candidates)} candidates, returning top {top_k}")
        return scored_candidates[:top_k]

    except Exception as e:
        logger.warning(f"Reranking failed, returning original candidates: {e}")
        # Graceful fallback: return candidates as-is
        for c in candidates:
            c["reranker_score"] = 0.0
        return candidates[:top_k]
