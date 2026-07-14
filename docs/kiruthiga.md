# 🔍 Kiruthiga — RAG Knowledge Agent

## 📋 Responsibilities
You manage the search engine. All other agents query you to get grounded context (job descriptions, interview question pools, grading rubrics).

1. **Milvus DB Orchestration**: Setup collections, schemas, and vector indexing inside the Milvus container.
2. **Text Chunking**: Write loader pipelines to split markdown/PDF files into semantic text chunks.
3. **Local Embedding Generation**: Load a sentence-transformers embedding model in memory to generate vector values.
4. **Hybrid Search Retrieval**: Implement search endpoints to query Milvus and return top context candidates.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Vector DB**: Milvus (gRPC port `19530` / HTTP port `9091`)
* **Libraries**: `pymilvus`, `sentence-transformers` (runs locally for embeddings)

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/rag/ingest` – Ingest documents, chunk, generate embeddings, and upload to Milvus.
* [ ] `POST /api/v1/rag/retrieve` – Query the vector store and return context chunks.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Mock retrieve**
  - Create a FastAPI service in `backend/agents/rag/`.
  - Expose `/retrieve` returning dummy rubric texts.
- [ ] **Day 2: Milvus Collection Configuration**
  - Connect to the local Milvus service (loaded from docker-compose).
  - Define collection index schemas (`id`, `category`, `text`, `vector`).
- [ ] **Day 3: Text Loader & Local Embeddings**
  - Implement parsing utilities to chunk coding challenges or JD expectations.
  - Load `all-MiniLM-L6-v2` locally to embed chunks and upload vectors.
- [x] **Day 4: Similarity Search Integration**
  - Implement similarity search endpoints and test retrieval scores.
- [ ] **Day 5: Production RAG Optimizations**
  - Integrate a Cross-Encoder model (like bge-reranker-base) to rerank Milvus retrieval context chunks.
  - Enforce partition metadata filtering constraints on collections to speed up search.
