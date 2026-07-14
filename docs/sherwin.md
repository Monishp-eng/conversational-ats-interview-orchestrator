# 🔐 Sherwin — Authentication & Session Agent

## 📋 Responsibilities
You manage candidate registration, security, and session management. Your agent guarantees that only authenticated candidates can access the interview flow.

1. **User Sign Up & Login**: Handle user registration and secure login endpoints.
2. **Password Cryptography**: Hash candidate passwords using `bcrypt` (never store raw passwords).
3. **Session & JWT Control**: Issue access tokens (JWT) containing candidate info and validate incoming authorization headers.
4. **Candidate PostgreSQL Tables**: Manage relational fields representing candidate profiles in the database.

## 🛠️ Tech Stack
# 🔐 Sherwin — Authentication & Session Agent

## 📋 Responsibilities
You manage candidate registration, security, and session management. Your agent guarantees that only authenticated candidates can access the interview flow.

1. **User Sign Up & Login**: Handle user registration and secure login endpoints.
2. **Password Cryptography**: Hash candidate passwords using `bcrypt` (never store raw passwords).
3. **Session & JWT Control**: Issue access tokens (JWT) containing candidate info and validate incoming authorization headers.
4. **Candidate PostgreSQL Tables**: Manage relational fields representing candidate profiles in the database.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Database**: PostgreSQL (referencing the candidates schema)
* **Security**: `passlib[bcrypt]`, `python-jose` (or `PyJWT`)

---

## 🔌 API Endpoint Checklist
* [x] `POST /api/v1/auth/signup` – Register a new candidate
* [x] `POST /api/v1/auth/login` – Login and receive JWT access token
* [x] `GET /api/v1/auth/session` – Get active session state

---

## 📅 Your Weekly Milestones

- [x] **Day 1: Microservice Setup**
  - Create a FastAPI service in `backend/agents/auth/`.
  - Expose signup and login routers returning mock JSON.
- [x] **Day 2: Database Connection**
  - Import `get_db` and candidate schemas from `backend/shared/`.
  - Implement SQLAlchemy queries to insert new candidates and retrieve login credentials.
- [x] **Day 3: Hashing & JWT Implementation**
  - Integrate password hashing verification.
  - Implement JWT token encoder/decoder utility.
- [x] **Day 4: Session Validation & Local Testing**
  - Test and verify security routes locally. Prevent unauthenticated access.
- [ ] **Day 5: Enterprise Security & Session Hardening**
  - Store JWT access tokens in HTTP-Only, Secure, SameSite=Strict cookies instead of browser localStorage.
  - Implement a Refresh Token rotation strategy (expiring every 24 hours) to prevent session hijacking.
