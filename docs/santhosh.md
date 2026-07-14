# 📋 Santhosh — Project Manager & Coordination Lead

## 📋 Responsibilities
You are the **Project Manager & Coordination Lead**. Your primary goal is to oversee the team's progress, verify task completion, coordinate git merges with Monish, and ensure that all microservices integrate smoothly.

1. **Task Tracking & Progress Audits**: Check daily that all 7 developers are hitting their weekly milestones (Auth, Resume, RAG, Planner, Conversational AI, Evaluation, Sandbox Coding).
2. **Schema & Endpoint Verification**: Ensure developer endpoints match the shared Pydantic payload models (inputs/outputs) to prevent routing crashes.
3. **Standup & Code Review Coordination**: Facilitate communication, clarify requirements, and coordinate daily updates.
4. **Dashboard & Report Auditing**: Review the telemetry metrics and verify that candidate scorecards and email formats align with recruitment criteria.

## 🛠️ Tech Stack
* **Project Management Tools**: GitHub Project boards, Kanban tracking.
* **API Testing Tools**: Postman, curl, FastAPI `/docs` OpenAPI UI.
* **Target Environment**: Local hybrid workstations & remote Linux model hosts.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Kickoff & Schema Alignment**
  - Verify that all developers have cloned the repo locally and successfully connected to the shared models server.
  - Setup a tracking dashboard or sheet matching the day-by-day task lists.
- [ ] **Day 2: Mock Endpoints Verification**
  - Run curls against every developer's mock API port to confirm they accept and return the exact Pydantic structures.
- [ ] **Day 3: Intermediate Progress Audit**
  - Double-check database schemas integration (PostgreSQL connection verification).
  - Verify Akshya is setting up the remote LLM servers correctly.
- [ ] **Day 4: Radar Charts & Dashboard Schema Checks**
  - Check the output of the Decision & Dashboard reports APIs.
- [ ] **Day 5: Final Loop Verification**
  - Assist Monish in testing the complete orchestrator loop and run QA checks on candidate reports.
