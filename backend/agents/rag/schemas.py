from typing import List, Optional
from pydantic import BaseModel
from backend.shared.schemas.agent_schemas import (
    IngestRequest,
    IngestResponse,
    RetrieveRequest,
    RetrieveResponse,
    RetrievalResult
)

# Extend IngestResponse to include chunks_ingested from Step 7
class RAGIngestResponse(IngestResponse):
    chunks_ingested: int
    storage: str

# Extend RetrievalResult to include category from Step 8
class RAGRetrievalResult(RetrievalResult):
    category: str

# Local RetrieveResponse conforming to Step 8
class RAGRetrieveResponse(BaseModel):
    results: List[RAGRetrievalResult]


# ================================================================
# Hybrid Search Schemas (Day 5 — Production RAG Optimizations)
# ================================================================

class HybridRetrieveRequest(BaseModel):
    """Request schema for hybrid search endpoint."""
    query: str
    category: Optional[str] = None
    top_k: int = 3
    use_reranker: bool = True

class HybridRetrievalResult(BaseModel):
    """Individual result from hybrid search with multi-signal scores."""
    text: str
    category: str
    dense_score: float        # Milvus cosine similarity score
    bm25_score: float         # BM25 keyword match score
    hybrid_score: float       # RRF fused score
    reranker_score: Optional[float] = None  # Cross-Encoder reranker score (if enabled)

class HybridRetrieveResponse(BaseModel):
    """Response schema for hybrid search endpoint."""
    results: List[HybridRetrievalResult]
    search_mode: str = "hybrid"  # "hybrid", "dense_only", "fallback"
