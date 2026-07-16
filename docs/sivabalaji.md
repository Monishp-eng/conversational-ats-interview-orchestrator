# 👤 Sivabalaji — Profile, Planning & Email Agent Developer

## 📋 Responsibilities
You own the candidate profile extraction, dynamic agenda planning, and email notifications microservices.

1. **Candidate Profile Agent**: Parse raw parsed CV text, query the remote LLM to structure it into standard JSON profiles, and save them in PostgreSQL.
2. **Interview Planner Agent**: Compile candidate profile details, retrieve relevant rubrics from Kiruthiga's RAG agent, and generate a customized step-by-step interview agenda checklist.
3. **Email & Notifications Agent**: Build transactional email senders (invitations, reminders) and recruiter HTML scorecards, executing them via background tasks.
4. **Database Integration**: Save candidate profiles, checklist agendas, and email delivery telemetry in PostgreSQL.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Server**: Connection to the remote Linux GPU server running `gemma3:4b`.
* **Database**: PostgreSQL (SQLAlchemy)
* **Ports**: Profile Agent runs on `8030`, Planner Agent runs on `8050`, Notification Agent runs on `8085`

---

## 🔌 API Endpoint Checklist
* [x] `POST /api/v1/profile/generate` – Structure raw text into JSON.
* [x] `POST /api/v1/planner/create` – Create customized interview plan.
* [x] `POST /api/v1/notify/email` – Send structured candidate or recruiter email.

---

## 📅 Your Weekly Milestones

- [x] **Day 1: Microservices Setup & Mocking**
  - Verify and run `backend/agents/candidate_profile/main.py` and `backend/agents/interview_planner/main.py`.
  - Expose endpoints returning static mock JSON structures for profiles and plans.
- [x] **Day 2: Structured Candidate Extraction**
  - Implement the LLM parser prompt to extract skills, projects, education, and certifications.
  - Save the resulting JSON object in the `candidate_profiles` table.
- [x] **Day 3: RAG Retrieval & Planner Prompting**
  - Write HTTP client to call Kiruthiga's RAG Agent (`http://localhost:8040/api/v1/rag/retrieve`).
  - Draft the planner prompt to assemble candidate info and grading criteria into 5-7 checklist steps.
- [x] **Day 4: Session Sync & Storage**
  - Link the generated checklist to the active SQL `interview_sessions` and `interview_plans` tables.
  - Verify data compatibility with Sabareesh (Resume) and Sanjai (Conversational core).
- [x] **Day 5: Email & Notifications Agent**
  - Implement the `/api/v1/notify/email` endpoint in `backend/agents/notification/main.py` on port `8085`.
  - Design Jinja2 HTML templates for candidate invitations and recruiter scorecards, sending them via SMTP/Resend.
  - Configure SQLAlchemy connection pooling (pool_size=20, max_overflow=10) on database engines.
  - Implement outbound email delivery tracking log tables (email_logs) in PostgreSQL.
