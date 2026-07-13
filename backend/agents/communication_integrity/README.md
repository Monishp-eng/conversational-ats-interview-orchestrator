# 🛡️ Communication & Integrity Agent
**Developer:** Ist (Module 1/2)

## 📋 Responsibilities
You are responsible for evaluating the candidate's professional soft-skills and detecting potential cheating:
1. **Communication Analysis**: Review transcripts/audio to evaluate grammar, fluency, vocabulary, and professional tone.
2. **Integrity Telemetry Ingestion**: Accept logs and WebSocket messages from the browser frontend tracking candidate activity:
   - Tab switches (`visibilitychange`)
   - Window blur events
   - Long periods of silence/idleness
   - Copy-paste event counts
3. **Score Generation**: Calculate separate `communication_score` and `integrity_score` and flag sessions that exceed fraud thresholds.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11) with WebSockets support.
* **Libraries**: `pydantic` for telemetry models, pandas/numpy for statistics.
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` for communication evaluation).

## 🔌 API Schema Contracts

### 1. Ingest Browser Telemetry Event (`POST /api/v1/integrity/telemetry`)
**Request Body (`TelemetryEventRequest`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c",
  "event_type": "tab_switch",
  "timestamp": "2026-07-13T09:15:00Z",
  "duration_seconds": 15
}
```
**Response Body (`TelemetryEventResponse`):**
```json
{
  "status": "logged",
  "integrity_violations_count": 3
}
```

### 2. Evaluate Communication & Telemetry Score (`POST /api/v1/eval/soft-skills`)
**Request Body (`SoftSkillsEvalRequest`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c",
  "transcript": "Um, so... I think that, like, FastAPI is very fast because of async...",
  "telemetry_events": [
    {"event_type": "tab_switch", "duration_seconds": 5},
    {"event_type": "copy_paste", "duration_seconds": 0}
  ]
}
```
**Response Body (`SoftSkillsEvalResponse`):**
```json
{
  "communication_score": 75,
  "communication_feedback": "Candidate is understandable and speaks with average vocabulary. There are some filler words ('like', 'um').",
  "integrity_score": 90,
  "integrity_flags": [
    "1 short tab switch detected"
  ],
  "is_flagged_for_review": false
}
```

---

## 📅 Ist's Communication & Integrity Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/communication_integrity/`.
  - Expose telemetry post routes and soft skills evaluation endpoint with mock outputs.
- [ ] **Day 2: WebSockets & Event Log**
  - Establish a WebSocket endpoint to stream real-time telemetry updates from the frontend client.
  - Store incoming telemetry event streams in PostgreSQL.
- [ ] **Day 3: LLM Communication Inquirer**
  - Build a prompt instructing the remote Linux model to analyze the text transcript for grammar, sentence flow, vocabulary, and professional presentation.
- [ ] **Day 4: Integrity Violation Analytics**
  - Implement scoring formula that drops the `integrity_score` based on tab-switch duration, copy-paste count, and flags sessions for recruiter review if it drops below a threshold (e.g. 70).
