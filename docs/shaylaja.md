# 💻 Shaylaja — Coding Assessment Agent

## 📋 Responsibilities
You are responsible for generating, executing, and grading candidate coding challenges (Python, SQL, Java).

1. **Challenge Ingestion**: Fetch a coding challenge with pre-defined test cases from Kiruthiga's RAG agent.
2. **Safe Code Execution Sandbox**: Build a runner to safely compile and run candidate-submitted code on local containers or restricted subprocess pools.
3. **Performance Metrics**: Capture execution runtime, memory allocations, and syntax/logic exceptions.
4. **LLM Code Review**: Query the LLM to grade code design, readability, clean-code practices, and Big O space/time complexity.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Execution Environment**: Subprocess sandbox with timeouts or docker execution.
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` in env).

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/eval/coding` – Run candidate's code against assertions and return scores.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup & Mocking**
  - Create a FastAPI service in `backend/agents/coding_assessment/`.
  - Expose `/eval/coding` returning a mock scoring response.
- [ ] **Day 2: Secure Local Sandbox Runner**
  - Implement a basic Python runner using Python's `subprocess` or `exec`.
  - **CRITICAL**: Enforce timeouts (e.g. max 2 seconds) and limit resources to prevent infinite loops or malicious system calls.
- [ ] **Day 3: Unit Tests Assertions**
  - Design the runner to load test case parameters, append assertions to candidate code, run it, and catch output.
- [ ] **Day 4: LLM Optimization Analysis**
  - Query the LLM to analyze the code syntax and return space/time complexities.
- [ ] **Day 5: Multi-Language support**
  - Test compiling mock SQL or Java solutions if required.
