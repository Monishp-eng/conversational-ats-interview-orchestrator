# RAG Knowledge Agent — Microservice Documentation

## Overview
The RAG (Retrieval-Augmented Generation) Knowledge Agent provides semantic search over interview knowledge bases (rubrics, policies, JD expectations) using **Milvus vector database** with **hybrid search** capabilities.

**Port**: `8040` | **Base URL**: `http://localhost:8040`

---

## Architecture

```
Query ──► Dense Search (Milvus HNSW, cosine) ──┐
                                                ├── RRF Fusion ──► Cross-Encoder Reranker ──► Results
Query ──► BM25 Sparse Keyword Search ──────────┘
```

### Components

| File | Purpose |
|------|---------|
| `main.py` | FastAPI app with startup warmup (embeddings + reranker + Milvus) |
| `router.py` | API endpoints: `/ingest`, `/retrieve`, `/hybrid-retrieve` |
| `service.py` | Core logic — dense search, hybrid search pipeline, fallback |
| `hybrid_search.py` | BM25 implementation + Reciprocal Rank Fusion (RRF) |
| `reranker.py` | Cross-Encoder reranker (`bge-reranker-base`) |
| `milvus_client.py` | Milvus connection, collection, and index management |
| `embeddings.py` | `all-MiniLM-L6-v2` sentence embedding model |
| `chunking.py` | Text chunker (500 chars, 50 overlap) |
| `schemas.py` | Pydantic request/response models |
| `config.py` | Environment-driven settings |
| `seed_kb.py` | Sample data seeder script |

---

## API Endpoints

### 1. `POST /api/v1/rag/ingest` — Ingest Document
```bash
curl -X POST http://localhost:8040/api/v1/rag/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "document_title": "Python Rubric",
    "content": "Evaluate candidate on decorators, AsyncIO, and GIL.",
    "category": "rubric"
  }'
```

**Response** (201):
```json
{
  "status": "success",
  "document_id": "abc-123",
  "chunks_count": 1,
  "chunks_ingested": 1
}
```

### 2. `POST /api/v1/rag/retrieve` — Dense Vector Search
```bash
curl -X POST http://localhost:8040/api/v1/rag/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "Python AsyncIO evaluation", "category": "rubric", "top_k": 3}'
```

**Response** (200):
```json
{
  "results": [
    {"text": "...", "score": 0.67, "category": "rubric"}
  ]
}
```

### 3. `POST /api/v1/rag/hybrid-retrieve` — Hybrid Search ⭐
```bash
curl -X POST http://localhost:8040/api/v1/rag/hybrid-retrieve \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How to evaluate Python AsyncIO skills?",
    "category": "rubric",
    "top_k": 3,
    "use_reranker": true
  }'
```

**Response** (200):
```json
{
  "results": [
    {
      "text": "Evaluate candidate on: decorators, AsyncIO, GIL...",
      "category": "rubric",
      "dense_score": 0.6715,
      "bm25_score": 2.3456,
      "hybrid_score": 0.032787,
      "reranker_score": 0.9823
    }
  ],
  "search_mode": "hybrid+reranker"
}
```

**Search modes**: `hybrid+reranker`, `hybrid`, `dense_only`, `fallback`

### 4. `GET /health` — Health Check
```bash
curl http://localhost:8040/health
```

---

## How It Works

### Hybrid Search Pipeline
1. **Over-fetch** from Milvus: `top_k × 3` candidates via dense cosine search
2. **BM25 scoring**: Score all candidates with BM25 keyword relevance
3. **RRF fusion**: Combine dense + BM25 rankings via Reciprocal Rank Fusion
4. **Cross-Encoder reranking** (optional): Rerank fused results with `bge-reranker-base`

### Why Hybrid?
- **Dense search** captures semantic meaning ("eval criteria" → "grading rubric")
- **BM25 search** captures exact keyword matches ("AsyncIO" → documents mentioning "AsyncIO")
- **RRF** combines both signals without needing weight tuning
- **Cross-Encoder** provides the most accurate final ranking

---

## Quick Start
```bash
# 1. Start Milvus
docker compose -f docker/docker-compose-models.yml up -d milvus etcd minio

# 2. Start RAG server
python -m uvicorn backend.agents.rag.main:app --host 127.0.0.1 --port 8040

# 3. Seed knowledge base
python backend/agents/rag/seed_kb.py

# 4. Test hybrid search
curl -X POST http://127.0.0.1:8040/api/v1/rag/hybrid-retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "Python AsyncIO", "top_k": 3, "use_reranker": true}'
```
