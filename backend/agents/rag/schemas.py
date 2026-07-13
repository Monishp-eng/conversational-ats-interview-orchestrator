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

# Extend RetrievalResult to include category from Step 8
class RAGRetrievalResult(RetrievalResult):
    category: str

# Local RetrieveResponse conforming to Step 8
class RAGRetrieveResponse(BaseModel):
    results: List[RAGRetrievalResult]
