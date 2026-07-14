# 🔐 Authentication & Session Agent
**Developer:** Sherwin

## 📋 Responsibilities
You are responsible for candidate identity and session control across the platform. Your module must:
1. **User Sign Up & Login**: Handle user registration and secure login.
2. **Password Hashing**: Securely store passwords using `bcrypt` / `passlib`.
3. **JWT Generation & Verification**: Issue secure tokens containing candidate details and expiration times.
4. **Session Control**: Handle PostgreSQL table creation/updates for active candidate states.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Database**: PostgreSQL (relational tables for candidate credentials)
* **Auth**: JSON Web Tokens (`PyJWT` or `python-jose`), `passlib[bcrypt]`

## 🔌 API Schema Contracts

### 1. User Registration (`POST /api/v1/auth/signup`)
**Request Body (`SignUpRequest`):**
```json
{
  "email": "candidate@example.com",
  "password": "SecurePassword123",
  "full_name": "John Doe"
}
```
**Response Body (`SignUpResponse`):**
```json
{
  "candidate_id": "8f8b056e-8ff5-4e08-bf2b-2321287b47b8",
  "email": "candidate@example.com",
  "full_name": "John Doe",
  "status": "registered"
}
```

### 2. User Login (`POST /api/v1/auth/login`)
**Request Body (`LoginRequest`):**
```json
{
  "email": "candidate@example.com",
  "password": "SecurePassword123"
}
```
**Response Body (`LoginResponse`):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "candidate": {
    "id": "8f8b056e-8ff5-4e08-bf2b-2321287b47b8",
    "email": "candidate@example.com",
    "full_name": "John Doe"
  }
}
```

---

## 📅 Sherwin's Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in this folder exposing a mock router.
  - Make sure the API matches the above JSON inputs/outputs exactly so the Project Lead can test API routing.
- [ ] **Day 2: DB Schema & Models**
  - Import shared configurations and SQLAlchemy models from `backend/shared/`.
  - Create the `candidates` table and run migrations/initializations.
- [ ] **Day 3: Core Cryptography**
  - Implement password hashing verification helpers.
  - Implement JWT token encoder/decoder utility.
- [ ] **Day 4: Integration & Testing**
  - Test authentication flow locally using SQLite (or a local Docker PostgreSQL container).
  - Ensure protected routes throw appropriate `401 Unauthorized` errors.
