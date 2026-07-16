# 🌐 Siddharth — Gateway, Orchestration & Integrity Developer

## 📋 Responsibilities
You own the central routing, workflow orchestration, and integrity proctoring layer. Your code ties all the individual developer microservices into a unified platform.

1. **API Gateway**: Maintain the FastAPI Reverse Proxy gateway (`backend/gateway/main.py`) that routes frontend requests to target agents.
2. **JWT Authentication**: Validate candidate access tokens at the gateway and inject identity headers downstream.
3. **LangGraph State Machine**: Implement the central orchestrator (`backend/orchestrator/`) mapping out nodes and conditional execution edges for screening, planning, dialogue, and evaluation.
4. **WebSocket Telemetry**: Manage real-time telemetry streaming paths for candidate activity.
5. **Integrity Agent**: Ingest browser activity signals (tab switches, window blurs), log them to PostgreSQL, and calculate candidate proctoring scores.

## 🛠️ Tech Stack
* **Frameworks**: FastAPI (routing), LangGraph (state machine)
* **Libraries**: `httpx` (async proxy requests), `pyjwt` (JSON Web Tokens)
* **Ports**: Gateway runs on `8000`, Orchestrator runs on `8020`, Integrity runs on `8075`

---

## 🔌 API Endpoint Checklist
* [ ] Gateway reverse proxy routes (`/api/v1/auth/*`, `/api/v1/interview/*`)
* [ ] Orchestrator loop triggers (`POST /api/v1/interview/start`, `POST /api/v1/interview/converse`)
* [ ] `POST /api/v1/eval/integrity` – Calculate proctoring scores based on log streams.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Base Setup & Gateway Reverse Proxy**
  - Verify and run `backend/gateway/main.py`.
  - Configure CORS, error handlers, and proxy path routing for auth and interview segments.
- [ ] **Day 2: JWT Verification & Header Injection**
  - Implement the Bearer JWT decoder to extract candidate claims.
  - Inject `X-Candidate-ID`, `X-Candidate-Email`, and `X-Candidate-Name` headers into downstream API calls.
- [ ] **Day 3: LangGraph Setup & Integrity API**
  - Build `backend/orchestrator/state.py` and `graph.py`.
  - Set up the `/api/v1/eval/integrity` endpoint to capture activity logs in PostgreSQL.
- [ ] **Day 4: Integration testing**
  - Connect with Sabareesh's and Sanjai's services.
  - Test and verify the end-to-end converse-and-evaluate state loop.
- [ ] **Day 5: Production Resilience & Rate Limiting**
  - Implement Redis token-bucket rate limiting at the API Gateway level (port 8000).
  - Add tenacity retry wrappers, timeouts, and circuit breakers to LangGraph orchestrator nodes.
