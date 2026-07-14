# 🧠 Akshya — Technical Evaluation Agent

## 📋 Responsibilities
You are responsible for grading the candidate's answers to technical questions. You inspect the text transcripts of the interview turns.

1. **Answer Grading**: Compare the candidate's transcribed answer against the grounded RAG grading rubric.
2. **Correctness, Depth & Reasoning Analysis**: Grade if the candidate's answer is accurate, detailed, and displays structured reasoning.
3. **Score Calculation**: Return a structured JSON containing a numerical score (0-100) and qualitative feedback.
4. **Asynchronous Triggering**: Design the API to be easily queryable by Santhosh's Orchestrator after each technical segment.
5. **Model Server Setup (DevOps)**: Configure and run the remote Linux GPU server model containers (Ollama, Whisper, Milvus) using `docker/docker-compose-models.yml`.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` in env).
* **Validation**: Pydantic models for strict structure parsing.
* **DevOps**: Docker, SSH

---

## 🔌 API Endpoint Checklist
* [x] `POST /api/v1/eval/technical` – Grade candidate's response against rubric.

---

## 📅 Your Weekly Milestones

- [x] **Day 1: Setup, Mocking & Server Setup**
  - Create a FastAPI service in `backend/agents/technical_evaluation/`.
  - Expose `/eval/technical` returning a mock scoring response.
  - SSH into the Linux GPU server and deploy the model stack: `docker compose -f docker/docker-compose-models.yml up -d`
  - Download Gemma 3 4B on the server: `docker exec -it remote-ollama ollama pull gemma3:4b`
- [x] **Day 2: LLM Evaluation Prompt**
  - Design a prompt instructing the remote model to evaluate candidate responses against provided rubrics.
  - Require the LLM to output details of its grading parameters (correctness, depth, reasoning) first, then determine the final score.
- [x] **Day 3: Pydantic Validation**
  - Integrate Pydantic models to parse and enforce JSON fields returned from the LLM.
- [x] **Day 4: Batch testing**
  - Run tests with correct, partially correct, and incorrect mock transcript answers. Verify that scores are correctly calibrated.
- [ ] **Day 5: Production Deployment & Concurrency Scaling**
  - Scale Ollama thread settings (OLLAMA_NUM_PARALLEL=4) to support concurrent candidate requests.
  - Implement a model warming script to preload Gemma 3 into GPU memory upon host reboot.
