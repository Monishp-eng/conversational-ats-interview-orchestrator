import logging
from fastapi import APIRouter, HTTPException, status
from backend.agents.rag.schemas import (
    IngestRequest,
    RAGIngestResponse,
    RetrieveRequest,
    RAGRetrieveResponse,
    HybridRetrieveRequest,
    HybridRetrieveResponse,
    HybridRetrievalResult
)
from backend.agents.rag.service import ingest_document, retrieve_context, hybrid_retrieve_context

logger = logging.getLogger("rag_agent.router")

router = APIRouter(prefix="/api/v1/rag", tags=["RAG Knowledge Agent"])

@router.post("/ingest", response_model=RAGIngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_doc(payload: IngestRequest):
    """
    Ingest a document: chunk it, generate embeddings, and upload to Milvus vector DB.
    """
    try:
        result = ingest_document(
            title=payload.document_title,
            content=payload.content,
            category=payload.category
        )
        return RAGIngestResponse(**result)
    except RuntimeError as e:
        logger.error(f"Milvus ingestion unavailable: {e}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        logger.error(f"Error during ingestion endpoint call: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}"
        )

@router.post("/retrieve", response_model=RAGRetrieveResponse)
async def retrieve_doc(payload: RetrieveRequest):
    """
    Query the vector store using dense similarity search and return matched context chunks.
    This is the basic retrieval endpoint (dense-only, no reranking).
    """
    try:
        results = retrieve_context(
            query=payload.query,
            category=payload.category,
            top_k=payload.top_k
        )
        return RAGRetrieveResponse(results=results)
    except Exception as e:
        logger.error(f"Error during retrieval endpoint call: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retrieval failed: {str(e)}"
        )

@router.post("/hybrid-retrieve", response_model=HybridRetrieveResponse)
async def hybrid_retrieve_doc(payload: HybridRetrieveRequest):
    """
    Hybrid Search Retrieval endpoint combining multiple search signals:
      1. Dense vector search (Milvus HNSW cosine similarity)
      2. Sparse keyword search (BM25)
      3. Reciprocal Rank Fusion (RRF) score merging
      4. Cross-Encoder reranking (optional, enabled by default)

    Returns results with multi-signal scores for transparency:
      - dense_score: Milvus cosine similarity
      - bm25_score: BM25 keyword relevance
      - hybrid_score: RRF fused ranking score
      - reranker_score: Cross-Encoder relevance score (if use_reranker=true)
    """
    try:
        result = hybrid_retrieve_context(
            query=payload.query,
            category=payload.category,
            top_k=payload.top_k,
            use_reranker=payload.use_reranker
        )
        
        # Convert result dicts to HybridRetrievalResult models
        hybrid_results = [
            HybridRetrievalResult(**r) for r in result["results"]
        ]
        
        return HybridRetrieveResponse(
            results=hybrid_results,
            search_mode=result["search_mode"]
        )
    except Exception as e:
        logger.error(f"Error during hybrid retrieval endpoint call: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Hybrid retrieval failed: {str(e)}"
        )
