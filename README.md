# 🚀 AI-Conversational HR Interview Platform

An enterprise-grade, Conversational AI-first HR Recruitment and Interview Platform. The system utilizes a centralized **LangGraph Orchestrator** to coordinate multiple decoupled FastAPI microservice agents (Authentication, Resume Screening, Candidate Profile Parsing, RAG, Interview Planning, Conversational Dialogue, Technical Evaluation, Coding Assessment, and Integrity Monitoring).

---

## 🏗️ System Architecture

```text
                           Candidate
                               │
                               ▼
                    Authentication Agent (Sherwin)
                               │
                               ▼
                       Resume Upload
                               │
                               ▼
                  Resume Screening Agent (Sabareesh)
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
      Resume Rejected                    Resume Accepted
             │                                   │
              ▼                                   ▼
       Email Communication (Shaylaja)     Candidate Profile Agent (Sivabalaji)
                                                 │
                                                 ▼
                                      RAG Knowledge Agent (Kiruthiga)
                                                 │
                                                 ▼
                                    Interview Planning Agent (Sivabalaji)
                                                 │
                                                 ▼
                                  Conversational Interview Agent (Sanjai)
                                                 │
              ┌───────────────┬────────────────┬────────────────┐
              ▼               ▼                ▼
       Technical        Communication      Integrity
       Evaluation         Evaluation       Monitoring
        (Akshya)           (Sanjai)        (Siddharth)
              └───────────────┴────────────────┴────────────────┘
                                                │
                                                ▼
                                    Decision & Report Agent (Santhosh)
                                                 │
                                                 ▼
                                      Recruiter Dashboard (Santhosh)
                                                 │
                                                 ▼
                                    Email Notification Agent (Shaylaja)
```

### 🧠 The LangGraph Orchestrator (Siddharth)
No agent talks to another agent directly. Instead, they all communicate through the central Orchestrator State developed by Siddharth (under the direction of Monish P):
```text
Conversation Agent ──> Orchestrator ──> Technical Agent ──> Orchestrator ──> Conversation Agent
```

---

## 👥 Team Work Allocation

The project is split among **8 members** as follows:

| Member | Role / Component | Folder | Key Responsibilities |
| :--- | :--- | :--- | :--- |
| **Monish P** | **Project Lead & Chief AI Architect** | [`docs/monish_p.md`](./docs/monish_p.md) | Technical architecture overview, master DB schemas, code review and branch merges. |
| **Siddharth** | Gateway, Orchestration & Integrity | [`backend/gateway/`](./backend/gateway/) & [`backend/orchestrator/`](./backend/orchestrator/) & [`docs/siddharth.md`](./docs/siddharth.md) | API Gateway routing, JWT decoding, compiling LangGraph workflows, and session integrity/proctoring telemetry. |
| **Sivabalaji** | Profile & Planner Agents | [`backend/agents/candidate_profile/`](./backend/agents/candidate_profile/) & [`backend/agents/interview_planner/`](./backend/agents/interview_planner/) & [`docs/sivabalaji.md`](./docs/sivabalaji.md) | Parsing CV text to JSON profiles via remote LLM, and compiling customized candidate interview plans. |
| **Santhosh** | **Project Manager & QA Lead** | [`docs/santhosh.md`](./docs/santhosh.md) | Progress coordination, verifying developer task milestones, schema and API compliance audits. |
| **Sanjai** | Conversational Core & Soft Skills | [`backend/agents/conversational_ai/`](./backend/agents/conversational_ai/) & [`backend/agents/communication_integrity/`](./backend/agents/communication_integrity/) | Voice conversation flow, Whisper STT client, ElevenLabs TTS, and fluency/grammar evaluation. |
| **Sherwin** | Auth Agent | [`backend/agents/auth/`](./backend/agents/auth/) | Sign up, login, JWT token generation, PostgreSQL session tables |
| **Sabareesh** | **Resume Screening & PM Assistant** | [`backend/agents/resume_screening/`](./backend/agents/resume_screening/) & [`docs/sabareesh.md`](./docs/sabareesh.md) | PDF parsing, OCR, ATS scoring, and partnering with Santhosh to monitor task workflow and git progress. |
| **Kiruthiga** | RAG Agent | [`backend/agents/rag/`](./backend/agents/rag/) | Milvus vector database, chunking loader, hybrid text search (BGE-M3) |
| **Akshya** | Tech Evaluation & DevOps | [`backend/agents/technical_evaluation/`](./backend/agents/technical_evaluation/) & [`docs/model_setup_guide.md`](./docs/model_setup_guide.md) | Technical transcript answers scoring, deploying remote Linux model containers (Ollama/Gemma3, Whisper). |
| **Shaylaja** | Email & Notifications Agent | [`backend/agents/notification/`](./backend/agents/notification/) & [`docs/shaylaja.md`](./docs/shaylaja.md) | Sending transactional candidate emails, scheduling updates, and recruiter HTML scorecard templates. |

---

## ⚙️ Hybrid Development Environment Setup

### 1. Developer Local Machine Setup (Windows/Mac/Linux)
Each developer runs their code locally on their own workstation to avoid port and file conflicts.

1. **Install Prerequisites**:
   - Python 3.11+
   - Git
   - Docker Desktop (to run local databases)

2. **Clone the repository**:
   ```bash
   git clone https://github.com/Monishp-eng/conversational-ats-interview-orchestrator.git
   cd conversational-ats-interview-orchestrator
   ```

3. **Configure Environment Variables**:
   Create a `.env` file in the root folder of your project (or in your agent's directory):
   ```env
   # Local Services Settings
   PORT=8000
   DATABASE_URL=postgresql://postgres:postgres@localhost:5432/hr_db
   REDIS_URL=redis://localhost:6379/0

   # Remote Linux GPU Model Server (Common for all developers)
   MODEL_SERVER_URL=http://10.11.58.35:11434
   WHISPER_SERVER_URL=http://10.11.58.35:9000
   OCR_SERVER_URL=http://10.11.58.35:9001
   MILVUS_HOST=10.11.58.35
   ```

4. **Spin up Local databases**:
   Use Docker compose to run PostgreSQL and Redis locally:
   ```bash
   docker compose -f docker/docker-compose.yml up -d
   ```

### 2. Central Linux Model Server Configuration
The heavy AI models run exclusively on the Linux server with GPU access.
- **LLM**: Run Ollama hosting `llama3` or `mistral` on port `11434`.
- **Whisper**: Run a containerized Faster-Whisper service on port `9000`.
- **PDF OCR**: Run a parsing API (e.g. Docling) on port `9001`.
