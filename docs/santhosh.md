# 👑 Santhosh — Project Lead & Manager

## 📋 Responsibilities
You are the **Chief AI Architect & Project Lead**. Your primary responsibility is the integration of the system, API routing, and the central state orchestration.

1. **LangGraph Orchestrator**: Direct the state transition flow between the Resume Screening Agent, Profile Agent, Conversational AI, and the individual evaluation nodes.
2. **API Gateway**: Manage the single entrypoint for the frontend client (FastAPI Gateway) to route HTTP/WebSockets traffic safely.
3. **Database Schema & Merges**: Oversee database schema tables, migrations, and git repository branches coordination.
4. **Integrity Telemetry Ingest & Dashboard**: Set up the telemetry WebSocket endpoints (to log candidate tab-switching, copy-pasting) and provide API statistics for the Recruiter Dashboard.

## 🛠️ Tech Stack
* **Frameworks**: FastAPI, LangGraph
* **Databases**: PostgreSQL (session schemas), Redis (real-time caches)
* **Hosting Target**: Linux Server / Docker Compose

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Gateway Routing**
  - Run the local database stack using `docker compose -f docker/docker-compose.yml up -d`.
  - Build the FastAPI Gateway to route requests to respective agent mock ports.
- [ ] **Day 2: LangGraph State Machine Schema**
  - Define the `InterviewState` structure in `backend/orchestrator/state.py`.
  - Compile the graph routing nodes using developer mock endpoints.
- [ ] **Day 3: WebSocket Telemetry Integration**
  - Implement the `/api/v1/integrity/telemetry` WebSocket in the gateway to receive browser activity events.
- [ ] **Day 4: Decision & Reporting API**
  - Expose recruiter analytical endpoints to fetch final results and display radar scores.
- [ ] **Day 5: Integration Testing**
  - Run the complete loop end-to-end with all developers' agents connected.
