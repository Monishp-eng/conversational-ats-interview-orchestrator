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
                  Resume Screening Agent (Sabarish)
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
      Resume Rejected                    Resume Accepted
             │                                   │
             ▼                                   ▼
      Email Communication               Candidate Profile Agent (Kiruthiga)
                                                │
                                                ▼
                                     RAG Knowledge Agent (Kiruthiga)
                                                │
                                                ▼
                                   Interview Planning Agent (Monish)
                                                │
                                                ▼
                                 Conversational Interview Agent (Monish)
                                                │
              ┌───────────────┬────────────────┬────────────────┬───────────────┐
              ▼               ▼                ▼               ▼
       Technical        Communication      Integrity       Coding
       Evaluation         Evaluation       Monitoring     Assessment
        (Akshya)             (Ist)            (Ist)       (Shailaja)
              └───────────────┴────────────────┴────────────────┴───────────────┘
                                                │
                                                ▼
                                    Decision & Report Agent (Ist)
                                                │
                                                ▼
                                     Recruiter Dashboard (Ist)
                                                │
                                                ▼
                                   Email Communication Agent (Ist)
```

### 🧠 The LangGraph Orchestrator (Project Lead)
No agent talks to another agent directly. Instead, they all communicate through the central Orchestrator State:
```text
Conversation Agent ──> Orchestrator ──> Technical Agent ──> Orchestrator ──> Conversation Agent
```

---

## 👥 Team Work Allocation

The project is split among **7 developers** as follows:

| Developer | Component | Folder | Key Responsibilities |
| :--- | :--- | :--- | :--- |
| **Sherwin** | Auth Agent | [`backend/agents/auth/`](./backend/agents/auth/) | Sign up, login, JWT token generation, PostgreSQL session tables |
| **Sabarish** | Resume Screening | [`backend/agents/resume_screening/`](./backend/agents/resume_screening/) | PDF parsing, OCR, ATS Score, JD matching, threshold accept/reject |
| **Kiruthiga** | Profile & RAG | [`backend/agents/candidate_profile/`](./backend/agents/candidate_profile/) & [`backend/agents/rag/`](./backend/agents/rag/) | JSON Profile generation, Milvus vector database, hybrid text search |
| **Monish** | Planner & Conv Core | [`backend/agents/interview_planner/`](./backend/agents/interview_planner/) & [`backend/agents/conversational_ai/`](./backend/agents/conversational_ai/) | Dialogue flow logic, dynamic interview plans, Whisper transcription client, ElevenLabs synthesis |
| **Akshya** | Tech Evaluation | [`backend/agents/technical_evaluation/`](./backend/agents/technical_evaluation/) | Transcript answers scoring against RAG rubric for correctness/depth |
| **Shailaja** | Coding Assessment | [`backend/agents/coding_assessment/`](./backend/agents/coding_assessment/) | Coding challenges database, secure sandbox code runner, test cases checks |
| **Ist** | soft skills, integrity & Report | [`backend/agents/communication_integrity/`](./backend/agents/communication_integrity/) & [`backend/agents/decision_reporting/`](./backend/agents/decision_reporting/) | Web telemetry (tab switch/copy-paste), fluency checks, final decision report synthesis, dashboard endpoints |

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
   git clone https://github.com/monishpandian/ai-conversational-hr-interview-platform.git
   cd ai-conversational-hr-interview-platform
   ```

3. **Configure Environment Variables**:
   Create a `.env` file in the root folder of your project (or in your agent's directory):
   ```env
   # Local Services Settings
   PORT=8000
   DATABASE_URL=postgresql://postgres:postgres@localhost:5432/hr_db
   REDIS_URL=redis://localhost:6379/0

   # Remote Linux GPU Model Server (Common for all developers)
   MODEL_SERVER_URL=http://<linux-gpu-server-ip>:11434
   WHISPER_SERVER_URL=http://<linux-gpu-server-ip>:9000
   OCR_SERVER_URL=http://<linux-gpu-server-ip>:9001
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
