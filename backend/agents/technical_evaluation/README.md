# 🧠 Technical Evaluation Agent
**Developer:** Akshya

## 📋 Responsibilities
You are responsible for grading the candidate's answers to technical questions. You inspect the transcripts generated during the interview:
1. **Response Evaluation**: Compare the candidate's transcribed answer against the grounded RAG grading rubric.
2. **Correctness, Depth, and Reasoning Analysis**: Analyze if the candidate is giving generic answers or demonstrating actual depth/reasoning.
3. **Score Calculation**: Return a structured JSON containing a numerical score (0-100) and qualitative feedback.
4. **Asynchronous Execution**: This agent runs in the background (or is triggered by the Orchestrator) after every technical question segment.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL`)
* **Libraries**: `pydantic` for strict score object validation

## 🔌 API Schema Contracts

### 1. Evaluate Technical Answer (`POST /api/v1/eval/technical`)
**Request Body (`TechnicalEvalRequest`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c",
  "question": "What is the difference between concurrency and parallelism in Python?",
  "candidate_answer": "Concurrency is doing many things at once, like using asyncio event loop. Parallelism is doing them at the exact same time, using multiprocessing.",
  "grading_rubric": "Expected key concepts: GIL (Global Interpreter Lock), CPU bound vs I/O bound, Event loop, Processes vs Threads."
}
```
**Response Body (`TechnicalEvalResponse`):**
```json
{
  "technical_score": 85,
  "criteria": {
    "correctness": 90,
    "depth": 80,
    "reasoning": 85
  },
  "feedback": "Candidate understood the concepts well and highlighted event loop vs multiprocessing, but did not explicitly mention how the GIL impacts threads in Python.",
  "key_skills_verified": ["Concurrency", "AsyncIO", "Multiprocessing"]
}
```

---

## 📅 Akshya's Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/technical_evaluation/`.
  - Expose `/api/v1/eval/technical` returning a mock evaluation response matching the contract.
- [ ] **Day 2: Prompt Engineering for Evaluation**
  - Write a robust prompt instructing the remote Linux LLM to score the candidate's response based *only* on the provided rubric.
  - Require structured reasoning before scoring to prevent rating inflation.
- [ ] **Day 3: Pydantic Schema Parsing**
  - Enforce strict JSON output using Pydantic validation to guarantee that the agent always returns the exact format required by the Orchestrator.
- [ ] **Day 4: Batch Testing**
  - Write a python script to pass a batch of mock transcripts and verify that scores accurately differentiate between a junior-level answer, a senior-level answer, and an incorrect answer.
