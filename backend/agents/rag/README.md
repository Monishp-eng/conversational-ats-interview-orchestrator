# 🔍 RAG Knowledge Agent
**Developer:** Kiruthiga (Module 2/2)

## 📋 Responsibilities
You manage the vector knowledge base of the platform. All other agents rely on you to fetch grounded context:
1. **Document Chunking & Embedding**: Ingest company docs, JD rubrics, coding challenges, and behavior questions, chunk them, and generate embeddings.
2. **Milvus Setup**: Maintain collection schemas and vector indexes in the Milvus instance.
3. **Hybrid Search & Retrieval**: Retrieve relevant context (e.g., specific coding questions, grading rubrics, or JD expectations) for the Interview Planner and Technical/Coding Evaluation agents.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Vector DB**: Milvus (exposing gRPC port `19530` / HTTP port `9091`)
* **Libraries**: `pymilvus`, `sentence-transformers` (runs locally for generating embeddings)
* **Ingestion Source**: Pre-seeded markdown files or PDFs representing coding questions, interview rubrics, and company policies.

## 🔌 API Schema Contracts

### 1. Ingest Knowledge Documents (`POST /api/v1/rag/ingest`)
**Request Body (`IngestRequest`):**
```json
{
  "document_title": "Python Developer JD Rubric",
  "content": "Evaluate candidate on: 1. Python decorators... 2. AsyncIO... 3. GIL details...",
  "category": "rubric"
}
```
**Response Body (`IngestResponse`):**
```json
{
  "status": "success",
  "document_id": "f516a50b-80df-498c-8f92-5d9c79218652",
  "chunks_count": 3
}
```

### 2. Retrieve Grounded Context (`POST /api/v1/rag/retrieve`)
**Request Body (`RetrieveRequest`):**
```json
{
  "query": "What are the questions and evaluation criteria for Python AsyncIO?",
  "category": "rubric",
  "top_k": 2
}
```
**Response Body (`RetrieveResponse`):**
```json
{
  "results": [
    {
      "text": "AsyncIO Rubric: Verify candidate's understanding of event loop, coroutines, and tasks. Ask: 'Explain how task scheduling works.'",
      "score": 0.89
    }
  ]
}
```

---

## 📅 Kiruthiga's RAG Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/rag/`.
  - Expose `/api/v1/rag/retrieve` returning static mock markdown rubrics.
- [ ] **Day 2: Milvus Collection Init**
  - Connect to the Milvus container (referencing `MILVUS_HOST` from shared config).
  - Define the collection schema: `id`, `category`, `text`, `vector` (embedding size 384 or 768).
- [ ] **Day 3: Ingestion Pipeline & Local Embeddings**
  - Write document loader and recursive character chunker.
  - Load a small local sentence-transformers model (e.g., `all-MiniLM-L6-v2`) in memory to encode chunks into vectors and upload to Milvus.
- [ ] **Day 4: Retrieval API & Hybrid Search**
  - Implement vector similarity retrieval.
  - Create test cases to search for matching rubrics when query is passed.
