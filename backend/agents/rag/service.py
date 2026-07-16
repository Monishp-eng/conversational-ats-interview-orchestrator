import logging
import uuid
from typing import List, Dict, Any
from backend.agents.rag.chunking import split_text
from backend.agents.rag.embeddings import embed, embed_many
from backend.agents.rag.milvus_client import load_collection, insert_with_partition, search_with_partition
from backend.agents.rag.schemas import RAGRetrievalResult
from backend.agents.rag.config import rag_settings

logger = logging.getLogger("rag_agent.service")

# Mock database fallback for offline testing / Day 1 compatibility
MOCK_RUBRICS = [
    {"text": "Python decorators rubric: verify understanding of wrapping functions, @wraps, and closures.", "category": "rubric"},
    {"text": "Python AsyncIO rubric: verify event loop, coroutines, tasks scheduling, and asyncio.gather.", "category": "rubric"},
    {"text": "Python GIL rubric: verify understanding of thread safety, CPU-bound vs I/O-bound tasks, and multiprocessing workaround.", "category": "rubric"},
    {"text": "Candidates should explain time complexity.", "category": "rubric"}
]

# Track if Milvus was successfully connected (reset on server restart)
_milvus_collection = None
_milvus_online = False
_milvus_checked = False

def initialize_milvus():
    """
    Try to initialize and load the Milvus collection.
    """
    global _milvus_collection, _milvus_online, _milvus_checked
    if _milvus_online and _milvus_collection is not None:
        return
    try:
        _milvus_collection = load_collection()
        _milvus_online = True
        _milvus_checked = True
        logger.info("Milvus connection verified and online.")
    except Exception as e:
        _milvus_collection = None
        _milvus_online = False
        _milvus_checked = False
        logger.warning(f"Milvus is offline or not configured. Falling back to mock retrieval mode. Error: {e}")

def ingest_document(title: str, content: str, category: str) -> Dict[str, Any]:
    """
    Ingest a document: chunk it, generate embeddings, and upload to Milvus.
    This endpoint only reports success after Milvus confirms the insert.
    """
    doc_id = str(uuid.uuid4())
    chunks = split_text(content)
    chunks_count = len(chunks)
    
    logger.info(f"Ingesting document '{title}': split into {chunks_count} chunks.")
    
    if not chunks:
        raise ValueError("The document did not contain text to index.")

    # Try connecting if not already connected
    if not _milvus_online:
        initialize_milvus()
        
    if not _milvus_online or _milvus_collection is None:
        raise RuntimeError("Milvus is unavailable; resume vectors were not stored.")

    try:
        logger.info("Generating embeddings for chunks...")
        embeddings = embed_many(chunks)
        if len(embeddings) != chunks_count:
            raise RuntimeError("Embedding count does not match the document chunk count.")

        ids = [f"{doc_id}_{i}" for i in range(chunks_count)]
        categories = [category] * chunks_count
        entities = [ids, categories, chunks, embeddings]

        logger.info(f"Uploading {chunks_count} chunks to Milvus partition '{category}'...")
        inserted = insert_with_partition(_milvus_collection, entities, category)
        if inserted != chunks_count:
            raise RuntimeError(f"Milvus confirmed {inserted} of {chunks_count} chunks.")
        logger.info("Partition-aware upload to Milvus completed successfully.")
    except Exception as e:
        logger.error(f"Failed to insert into Milvus: {e}")
        raise RuntimeError(f"Milvus insert failed: {e}") from e

    return {
        "status": "stored_in_milvus",
        "document_id": doc_id,
        "chunks_count": chunks_count,
        "chunks_ingested": chunks_count,
        "storage": "milvus",
    }

def retrieve_context(query: str, category: str, top_k: int = 3) -> List[RAGRetrievalResult]:
    """
    Retrieve matching context chunks based on dense vector similarity search.
    If Milvus is offline or fails, falls back to keyword-based mock search.
    """
    if not _milvus_online:
        initialize_milvus()
        
    if _milvus_online and _milvus_collection is not None:
        try:
            logger.info(f"Performing partition-scoped similarity search for query: '{query}'")
            query_vector = embed(query)
            
            # Partition-scoped search (only scans the target category partition)
            results = search_with_partition(
                collection=_milvus_collection,
                query_vectors=[query_vector],
                category=category,
                top_k=top_k
            )
            
            retrieved_chunks = []
            for hits in results:
                for hit in hits:
                    retrieved_chunks.append(RAGRetrievalResult(
                        text=hit.entity.get("text"),
                        score=float(hit.score),
                        category=hit.entity.get("category")
                    ))
            return retrieved_chunks
            
        except Exception as e:
            logger.error(f"Milvus search failed, falling back to mock search: {e}")
            
    # Mock retrieval logic (keyword matching fallback)
    logger.info("Executing mock/keyword retrieval fallback.")
    matched_results = []
    
    # Filter by category if provided
    candidates = MOCK_RUBRICS
    if category:
        candidates = [c for c in MOCK_RUBRICS if c["category"] == category]
        
    # Standard keyword match score
    query_words = set(query.lower().split())
    for item in candidates:
        text_lower = item["text"].lower()
        score = 0.0
        if query_words:
            matches = sum(1 for w in query_words if w in text_lower)
            score = float(matches) / len(query_words)
            
        if score > 0.0 or len(matched_results) == 0:
            matched_results.append(RAGRetrievalResult(
                text=item["text"],
                score=round(max(score, 0.5), 2),
                category=item["category"]
            ))
            
    # Sort by score descending and return top_k
    matched_results.sort(key=lambda x: x.score, reverse=True)
    return matched_results[:top_k]


# ================================================================
# Hybrid Search Retrieval (Day 5 — Production RAG Optimizations)
# ================================================================

def hybrid_retrieve_context(
    query: str,
    category: str = None,
    top_k: int = 3,
    use_reranker: bool = True
) -> Dict[str, Any]:
    """
    Production hybrid search pipeline combining:
      1. Dense vector search (Milvus HNSW cosine similarity)
      2. Sparse keyword search (BM25 scoring)
      3. Reciprocal Rank Fusion (RRF) to merge rankings
      4. Cross-Encoder reranking (optional, bge-reranker-base)

    Over-fetches from Milvus by OVERFETCH_MULTIPLIER to give downstream
    BM25 and reranker more candidates to work with.

    Args:
        query: The user's search query.
        category: Optional category filter (e.g., 'rubric', 'policy').
        top_k: Number of final results to return.
        use_reranker: Whether to apply Cross-Encoder reranking.

    Returns:
        Dict with 'results' list and 'search_mode' string.
    """
    from backend.agents.rag.hybrid_search import hybrid_search_with_bm25
    from backend.agents.rag.reranker import rerank

    if not _milvus_online:
        initialize_milvus()

    if _milvus_online and _milvus_collection is not None:
        try:
            overfetch_k = top_k * rag_settings.OVERFETCH_MULTIPLIER
            logger.info(f"Hybrid search: over-fetching {overfetch_k} candidates from Milvus for query: '{query}'")

            query_vector = embed(query)

            search_params = {
                "metric_type": "COSINE",
                "params": {"ef": max(64, overfetch_k * 2)}
            }

            # Step 1: Dense vector search from Milvus (over-fetch, partition-scoped)
            results = search_with_partition(
                collection=_milvus_collection,
                query_vectors=[query_vector],
                category=category,
                top_k=overfetch_k,
                search_params=search_params
            )

            # Extract candidate texts, metadata, and dense scores
            candidate_texts = []
            candidate_metadata = []
            dense_scores = []

            for hits in results:
                for hit in hits:
                    candidate_texts.append(hit.entity.get("text"))
                    candidate_metadata.append({"category": hit.entity.get("category", "")})
                    dense_scores.append(float(hit.score))

            if not candidate_texts:
                logger.warning("Milvus returned no results for hybrid search.")
                return {"results": [], "search_mode": "hybrid"}

            # Step 2: Hybrid BM25 + Dense fusion via RRF
            hybrid_results = hybrid_search_with_bm25(
                query=query,
                candidate_texts=candidate_texts,
                candidate_metadata=candidate_metadata,
                dense_scores=dense_scores,
                top_k=overfetch_k if use_reranker else top_k
            )

            # Step 3: Cross-Encoder reranking (optional)
            if use_reranker and hybrid_results:
                logger.info(f"Applying Cross-Encoder reranking on {len(hybrid_results)} candidates...")
                reranked = rerank(query, hybrid_results, top_k=top_k)
                return {"results": reranked, "search_mode": "hybrid+reranker"}
            else:
                return {"results": hybrid_results[:top_k], "search_mode": "hybrid"}

        except Exception as e:
            logger.error(f"Hybrid search failed: {e}", exc_info=True)

    # Fallback: mock keyword search
    logger.info("Hybrid search falling back to mock retrieval.")
    fallback_results = retrieve_context(query, category, top_k)
    return {
        "results": [
            {
                "text": r.text,
                "category": r.category,
                "dense_score": r.score,
                "bm25_score": 0.0,
                "hybrid_score": r.score,
                "reranker_score": None
            }
            for r in fallback_results
        ],
        "search_mode": "fallback"
    }
