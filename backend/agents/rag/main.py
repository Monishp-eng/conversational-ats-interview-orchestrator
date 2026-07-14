import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

import logging
import uvicorn
from fastapi import FastAPI
from backend.agents.rag.config import rag_settings
from backend.agents.rag.router import router
from backend.agents.rag.service import initialize_milvus
from backend.agents.rag.embeddings import get_embedding_model

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("rag_agent")

app = FastAPI(
    title="RAG Knowledge Agent",
    description="Vector DB Knowledge Base Microservice for AI-Conversational HR Interview Platform",
    version="1.0.0"
)

@app.on_event("startup")
async def startup_event():
    """
    On startup, load the embedding model in memory and verify connection to Milvus.
    """
    logger.info("Initializing RAG Agent service...")
    
    # 1. Warm up embedding model
    try:
        get_embedding_model()
    except Exception as e:
        logger.error(f"Startup warning: Embedding model initialization failed: {e}")
        
    # 2. Test Milvus connection
    try:
        initialize_milvus()
    except Exception as e:
        logger.error(f"Startup warning: Milvus initialization failed: {e}")

@app.get("/health")
async def health_check():
    """
    Service health check endpoint.
    """
    from backend.agents.rag.service import _milvus_online
    return {
        "status": "healthy",
        "milvus_connected": _milvus_online,
        "embedding_model": rag_settings.EMBEDDING_MODEL_NAME
    }

# Register routing
app.include_router(router)

if __name__ == "__main__":
    logger.info(f"Starting uvicorn server on port {rag_settings.RAG_PORT}...")
    uvicorn.run("backend.agents.rag.main:app", host="0.0.0.0", port=rag_settings.RAG_PORT, reload=True)
