# 🤝 Contributing to Enterprise Conversational ATS Interview Orchestrator

Thank you for contributing! This guide outlines the development standards, architectural principles, testing requirements, and submission process for contributing to the Enterprise Conversational ATS Interview Orchestrator.

---

## 🏗️ Architectural Guiding Principles

1. **Decoupled Microservice Agents**: Each agent located under `backend/agents/` must operate independently with explicit Pydantic input/output schemas.
2. **LangGraph Pipeline State Machine**: All post-interview evaluations must be orchestrated cleanly through state transitions in `backend/orchestrator/graph.py`.
3. **Resilient AI Execution**: Every remote LLM call (Ollama, Whisper, Milvus) must have a deterministic, structured fallback heuristic so system operations never fail due to remote model server timeouts.
4. **Database Parameterization & Safety**: Use SQLAlchemy ORM parameterized queries exclusively. Never interpolate raw strings into database execution.
5. **No Synthetic Fallback Degraded Data**: Always preserve actual candidate resume details, email addresses, and per-turn scoring telemetry.

---

## 💻 Local Setup & Development Workflow

### 1. Environment Preparation
```bash
# Clone the repository
git clone https://github.com/your-org/conversational-ats-interview-orchestrator.git
cd conversational-ats-interview-orchestrator

# Create Python virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install backend dependencies
pip install -r requirements.txt

# Setup frontend dependencies
cd frontend
npm install
cd ..
```

### 2. Running Microservices locally
```bash
# Start backend API Gateway and all agents (Port 8000)
python backend/gateway/main.py

# In a separate terminal, start Vite frontend (Port 8080)
npm run dev --prefix frontend
```

---

## 🧪 Testing & Verification Standards

Before submitting any Pull Request, verify that all test suites pass:

```bash
# Run all backend unit & integration tests
pytest

# Run specific agent test suite
pytest tests/test_conversational_ai.py
pytest tests/test_decision_reporting.py
pytest tests/test_siddharth_gateway_orchestrator.py
```

### Writing New Tests
- Place integration test cases in `tests/`.
- Ensure new API routes have corresponding test coverage verifying:
  - 200 OK happy path
  - Non-zero score calculations
  - Error fallback execution (when LLM is offline)

---

## 🎨 Code Style Guidelines

- **Python**: Follow PEP 8 guidelines. Use type hints (`typing`) on all function signatures.
- **FastAPI**: Define explicit Pydantic request and response schemas in `backend/shared/schemas/agent_schemas.py` or agent local `schemas.py`.
- **TypeScript**: Avoid `any` types. Define clear interface types for domain models in React components.
- **Styling**: Use Vanilla Tailwind CSS utility classes adhering to the dark mode design tokens.

---

## 🚀 Pull Request Checklist

- [ ] Code compiles without errors (`py_compile` / `tsc`).
- [ ] All 114+ pytest tests pass cleanly.
- [ ] No hardcoded secrets or plaintext App Passwords in `.env`.
- [ ] Added/updated unit tests covering new feature branches.
- [ ] Updated `docs/Architecture.md` if function signatures or data flows changed.
