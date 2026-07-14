# 👑 Monish P — Project Lead & Chief AI Architect

## 📋 Responsibilities
You are the **Chief AI Architect & Project Lead**. You oversee the overall system design, manage database structures, review developer code integrations, and coordinate progress.

1. **System Architecture**: Direct the integration flow between the API Gateway, LangGraph Orchestrator, and individual agent microservices.
2. **Database Master Design**: Design PostgreSQL master schemas, SQLAlchemy models, and Redis caching layers in `backend/shared/`.
3. **Code Reviews & Merges**: Review and merge code contributions and pull requests from all developers.
4. **Technical Oversight**: Provide guidance to Siddharth (Gateway/Orchestrator), Sivabalaji (Profile/Planner), and the rest of the team.

## 🛠️ Tech Stack
* **Architecture**: FastAPI microservice architecture, Docker compose
* **Databases**: PostgreSQL master, Redis caches, Milvus standalone config
* **Coordination**: GitHub PR reviews, system integration verification

---

## 📅 Your Weekly Milestones

- [x] **Day 1: Project Scaffolding & Local DB Setup**
  - Verify and merge initial microservices scaffolding.
  - Review that the local database stack (Postgres/Redis) spins up cleanly via Docker.
- [x] **Day 2: Shared Schema Audits**
  - Validate database schemas and shared Pydantic model updates pushed by developers.
  - Help Siddharth verify the LangGraph state model mapping.
- [x] **Day 3: Model Connections & RAG Verification**
  - Verify connection performance to Akshya's remote GPU server.
  - Assist Kiruthiga with seeding job description rubrics.
- [x] **Day 4: Integration Merges**
  - Lead integration checks by connecting Auth, Resume, and Profile services.
  - Audit database state changes during simulated candidate login and resume uploads.
