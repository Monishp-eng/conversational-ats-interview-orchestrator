# 🛡️ Shaylaja — Communication & Integrity Agent

## 📋 Responsibilities
You manage candidate proctoring logs and evaluate professional soft skills based on transcription patterns.

1. **Integrity Proctoring Agent**: Ingest browser activity signals (tab switches, window blurs) via REST and WebSocket connections, logging them in PostgreSQL.
2. **Communication Evaluation Agent**: Query the remote LLM server to analyze candidate speaking fluency, professional tone, grammar, and vocabulary clarity.
3. **Database Integration**: Save proctoring events and soft skills scores under active interview sessions in PostgreSQL.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: `websockets` (Websocket connections proxy), `httpx` (sending prompts to Ollama)
* **Ports**: Communication & Integrity Agent runs on `8075`

---

## 🔌 API Endpoint Checklist
* [x] `POST /api/v1/integrity/telemetry` – Log proctoring events.
* [x] `WS /api/v1/integrity/telemetry/ws/{session_id}` – Real-time browser telemetry.
* [x] `POST /api/v1/eval/soft-skills` – Score speaking fluency and vocabulary.

---

## 📅 Your Weekly Milestones

- [x] **Day 1: Microservices Setup & Mocking**
  - Create the FastAPI service structure in `backend/agents/communication_integrity/`.
  - Expose `/api/v1/integrity/telemetry` returning mock success payloads.
- [x] **Day 2: WebSocket Ingestion**
  - Implement active WebSocket routing channels to stream events in real time.
  - Store telemetry events in the PostgreSQL `telemetry_events` table.
- [x] **Day 3: LLM Soft Skills Evaluator**
  - Draft grading prompts instructing Gemma 3 how to score vocabulary and clarity.
  - Incorporate a fallback parser evaluating transcript parameters locally if LLM is offline.
- [x] **Day 4: Unit Testing & Verification**
  - Build `test_communication_integrity.py` to automate payload evaluations.
  - Verify that final score calculations are correctly logged in SQLAlchemy database layers.
- [ ] **Day 5: Telemetry Throttling & Ingestion Security**
  - Implement event throttling in the WebSocket telemetry receiver to ignore repeat signals within a 500ms window.
  - Secure active connection endpoints using payload validations.
