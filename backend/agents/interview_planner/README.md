# 📅 Interview Planning Agent
**Developer:** Monish P (Project Lead)

## 📋 Responsibilities
Your module builds the interview agenda dynamically before the conversational stage begins. This ensures the interview targets the candidate's exact background and the job requirements:
1. **Inputs Processing**: Receive the Candidate Profile (skills, projects, education) and the target Job Description (JD).
2. **Context Enrichment**: Call the RAG Agent to retrieve relevant questions and grading rubrics based on the candidate's core tech stack.
3. **Structured Plan Generation**: Generate a sequenced checklist of interview steps (e.g., Intro → Projects → Python → FastAPI → SQL → Coding → Behavior → Closing).
4. **Save Plan**: Persist the generated plan in PostgreSQL so other agents know the current active stage.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Endpoint**: Central Linux LLM server (via `MODEL_SERVER_URL`)
* **Database**: PostgreSQL (SQLAlchemy models imported from `backend/shared/`)

## 🔌 API Schema Contracts

### 1. Create Interview Plan (`POST /api/v1/planner/create`)
**Request Body (`CreatePlanRequest`):**
```json
{
  "candidate_id": "8f8b056e-8ff5-4e08-bf2b-2321287b47b8",
  "job_description_id": "jd-python-dev-123"
}
```
**Response Body (`CreatePlanResponse`):**
```json
{
  "plan_id": "p7a8f902-61a0-47cb-b09e-9d2207b5a83a",
  "steps": [
    "Introduction & Icebreaker",
    "Deep Dive: Projects (AI HR Platform)",
    "Technical Assessment: Python & FastAPI",
    "Technical Assessment: SQL & Relational Databases",
    "Live Coding: Fibonacci and Array optimization",
    "Behavioral Questions: Collaboration & Stress Management",
    "Closing & Candidate Q&A"
  ],
  "current_step_index": 0
}
```

---

## 📅 Monish P's Planning Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/interview_planner/`.
  - Expose `/api/v1/planner/create` returning mock plan steps.
- [ ] **Day 2: Profile & RAG Integration**
  - Load the Candidate Profile from the database.
  - Query Kiruthiga's RAG Agent to fetch specific evaluation rubrics for the candidate's listed skills.
- [ ] **Day 3: LLM Planning Prompt**
  - Write a prompt to assemble the profile, JD requirements, and RAG questions into a clean structured list of steps.
  - Output this list using Pydantic JSON validation.
- [ ] **Day 4: Database Persistence**
  - Save the generated plan to the PostgreSQL `interview_plans` table.
  - Test and verify end-to-end plan generation.
