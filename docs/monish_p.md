# 👑 Monish P — Project Lead & Chief AI Architect

## 📋 Responsibilities
You are the **Chief AI Architect & Project Lead**. You own the technical core, API gateway routing, LangGraph orchestration, database design, and the Candidate Profile & Interview Planner Agents.

1. **LangGraph Orchestrator**: Direct the state transition flow between the Resume Screening Agent, Profile Agent, Conversational AI, and the individual evaluation nodes.
2. **API Gateway**: Manage the single entrypoint for the frontend client (FastAPI Gateway) to route HTTP/WebSockets traffic safely.
3. **Database Schema & Code Merges**: Maintain central PostgreSQL schemas, SQLAlchemy models, and merge developers' pull requests.
4. **Candidate Profile & Planner Agents**: Develop the profile parser and dynamic step-by-step interview plan generator.

## 🛠️ Tech Stack
* **Frameworks**: FastAPI, LangGraph, SQLAlchemy/SQLModel
* **Databases**: PostgreSQL (relational schemas), Redis (real-time caches)
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` in env).

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/profile/generate` – Convert raw CV text to structured JSON profile.
* [ ] `POST /api/v1/planner/create` – Fetch profile + JD, query RAG, and generate sequenced checklist steps.
* [ ] Gateway endpoints & LangGraph Orchestrator routes.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Base Setup & Gateway Routing**
  - Run the local database stack using `docker compose -f docker/docker-compose.yml up -d`.
  - Build the FastAPI Gateway routing structures.
  - Setup agent boilerplates in `backend/agents/candidate_profile/` and `backend/agents/interview_planner/`.
- [ ] **Day 2: LangGraph State Machine & Schema**
  - Define the `InterviewState` structure in `backend/orchestrator/state.py`.
  - Compile the graph routing nodes using developers' mock endpoints.
  - Implement the Profile extraction LLM prompt.
- [ ] **Day 3: RAG Integration & Planning Prompt**
  - Query RAG to pull evaluation rubrics.
  - Implement the planner prompt to assemble the profile and rubrics into a detailed checklist.
- [ ] **Day 4: Database Storage & Orchestration Loop**
  - Connect WebSocket telemetry endpoints in the gateway.
  - Test and verify the candidate converse-and-evaluate state loop end-to-end.
