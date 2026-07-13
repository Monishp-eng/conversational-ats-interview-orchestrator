# 👤 Sivabalaji — Profile & Planning Agent Developer

## 📋 Responsibilities
You own the candidate profile extraction and dynamic agenda planning microservices.

1. **Candidate Profile Agent**: Parse raw parsed CV text, query the remote LLM server to structure it into standard JSON profiles, and save them in PostgreSQL.
2. **Interview Planner Agent**: Compile candidate profile details, retrieve relevant rubrics from Kiruthiga's RAG agent, and generate a customized step-by-step interview agenda checklist.
3. **Database Integration**: Save candidate profiles and checklist agendas under active interview sessions in PostgreSQL.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Server**: Connection to the remote Linux GPU server running `gemma3:4b`.
* **Database**: PostgreSQL (SQLAlchemy)
* **Ports**: Profile Agent runs on `8030`, Planner Agent runs on `8050`

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/profile/generate` – Structure raw text into JSON.
* [ ] `POST /api/v1/planner/create` – Create customized interview plan.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Microservices Setup & Mocking**
  - Verify and run `backend/agents/candidate_profile/main.py` and `backend/agents/interview_planner/main.py`.
  - Expose endpoints returning static mock JSON structures for profiles and plans.
- [ ] **Day 2: Structured Candidate Extraction**
  - Implement the LLM parser prompt to extract skills, projects, education, and certifications.
  - Save the resulting JSON object in the `candidate_profiles` table.
- [ ] **Day 3: RAG Retrieval & Planner Prompting**
  - Write HTTP client to call Kiruthiga's RAG Agent (`http://localhost:8040/api/v1/rag/retrieve`).
  - Draft the planner prompt to assemble candidate info and grading criteria into 5-7 checklist steps.
- [ ] **Day 4: Session Sync & Storage**
  - Link the generated checklist to the active SQL `interview_sessions` and `interview_plans` tables.
  - Verify data compatibility with Sabareesh (Resume) and Sanjai (Conversational core).
