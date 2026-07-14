import logging
from fastapi import APIRouter, HTTPException, status
from backend.agents.rag.schemas import (
    IngestRequest,
    RAGIngestResponse,
    RetrieveRequest,
    RAGRetrieveResponse
)
from backend.agents.rag.service import ingest_document, retrieve_context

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
    except Exception as e:
        logger.error(f"Error during ingestion endpoint call: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(e)}"
        )

@router.post("/retrieve", response_model=RAGRetrieveResponse)
async def retrieve_doc(payload: RetrieveRequest):
    """
    Query the vector store and return matched context chunks.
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
