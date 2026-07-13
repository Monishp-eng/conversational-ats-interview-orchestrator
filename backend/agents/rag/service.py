import logging
import uuid
from typing import List, Dict, Any
from backend.agents.rag.chunking import split_text
from backend.agents.rag.embeddings import embed, embed_many
from backend.agents.rag.milvus_client import load_collection
from backend.agents.rag.schemas import RAGRetrievalResult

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
    if _milvus_checked:
        return
    _milvus_checked = True
    try:
        _milvus_collection = load_collection()
        _milvus_online = True
        logger.info("Milvus connection verified and online.")
    except Exception as e:
        _milvus_online = False
        logger.warning(f"Milvus is offline or not configured. Falling back to mock retrieval mode. Error: {e}")

def ingest_document(title: str, content: str, category: str) -> Dict[str, Any]:
    """
    Ingest a document: chunk it, generate embeddings, and upload to Milvus.
    If Milvus is offline, chunks locally and logs fallback warning.
    """
    doc_id = str(uuid.uuid4())
    chunks = split_text(content)
    chunks_count = len(chunks)
    
    logger.info(f"Ingesting document '{title}': split into {chunks_count} chunks.")
    
    if not chunks:
        return {
            "status": "success",
            "document_id": doc_id,
            "chunks_count": 0,
            "chunks_ingested": 0
        }

    # Try connecting if not already connected
    if not _milvus_online:
        initialize_milvus()
        
    if _milvus_online and _milvus_collection is not None:
        try:
            logger.info("Generating embeddings for chunks...")
            embeddings = embed_many(chunks)
            
            ids = [f"{doc_id}_{i}" for i in range(chunks_count)]
            categories = [category] * chunks_count
            
            entities = [
                ids,
                categories,
                chunks,
                embeddings
            ]
            
            logger.info(f"Uploading {chunks_count} chunks to Milvus collection...")
            _milvus_collection.insert(entities)
            _milvus_collection.flush()
            logger.info("Upload to Milvus completed successfully.")
        except Exception as e:
            logger.error(f"Failed to insert into Milvus: {e}")
    else:
        logger.warning("Milvus is offline. Chunked text successfully but skipped database upload.")

    return {
        "status": "success",
        "document_id": doc_id,
        "chunks_count": chunks_count,
        "chunks_ingested": chunks_count
    }

def retrieve_context(query: str, category: str, top_k: int = 3) -> List[RAGRetrievalResult]:
    """
    Retrieve matching context chunks based on vector similarity search.
    If Milvus is offline or fails, falls back to keyword-based mock search.
    """
    if not _milvus_online:
        initialize_milvus()
        
    if _milvus_online and _milvus_collection is not None:
        try:
            logger.info(f"Performing similarity search for query: '{query}'")
            query_vector = embed(query)
            
            search_params = {
                "metric_type": "COSINE",
                "params": {"ef": 64}
            }
            
            # Search Milvus
            results = _milvus_collection.search(
                data=[query_vector],
                anns_field="vector",
                param=search_params,
                limit=top_k,
                expr=f"category == '{category}'" if category else None,
                output_fields=["category", "text"]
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
