# 👤 Monish P — Candidate Profile & Interview Planning Agent

## 📋 Responsibilities
You convert raw resume texts into structured profile summaries, then create a dynamic, candidate-specific interview plan based on the Job Description and RAG context.

1. **Profile Generation**: Receive raw text from the resume scanner and use the LLM to extract structured details (skills, projects, education).
2. **Context Assembly**: Request grading rubrics from Kiruthiga's RAG Agent targeting candidate's skills.
3. **Plan Synthesis**: Generate a step-by-step interview agenda (Intro → Projects → Skills Assessment → Coding → Closing).
4. **Save Session Plan**: Save the profile JSON and interview steps list in the database under candidate sessions.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` in env).
* **Database**: PostgreSQL (SQLAlchemy schema imports).

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/profile/generate` – Convert raw CV text to structured JSON profile.
* [ ] `POST /api/v1/planner/create` – Fetch profile + JD, query RAG, and generate sequenced checklist steps.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Mock endpoints**
  - Create services in `backend/agents/candidate_profile/` and `backend/agents/interview_planner/`.
  - Expose `/profile/generate` and `/planner/create` endpoints returning mock structures.
- [ ] **Day 2: Profile Extraction LLM Prompt**
  - Write a prompt to convert unformatted strings into JSON profile structures using LLM schemas.
- [ ] **Day 3: RAG Integration & Planning Prompt**
  - Query the RAG Agent to pull evaluation rubrics.
  - Implement the planner prompt to assemble the profile and rubrics into a detailed checklist.
- [ ] **Day 4: Save & Verify**
  - Save outputs into PostgreSQL and verify formatting with Sanjais' Conversational AI inputs.
