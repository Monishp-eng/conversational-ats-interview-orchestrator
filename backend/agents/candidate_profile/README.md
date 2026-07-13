# 👤 Candidate Profile Agent
**Developer:** Monish P (Project Lead)

## 📋 Responsibilities
Your module converts the raw parsed text from the resume screening step into a standardized structured profile. This profile becomes the main memory and context provider for the interview session:
1. **JSON Extraction**: Convert unformatted text to standard JSON schemas.
2. **Schema Parsing**: Populate details such as skills, projects, work experience, education, and certifications.
3. **Save to Database**: Save the resulting JSON profile structure under the candidate's active session in PostgreSQL.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Model Endpoint**: Local LLM server running on the remote Linux GPU server.
* **Database**: PostgreSQL (SQLAlchemy models imported from `backend/shared/`)

## 🔌 API Schema Contracts

### 1. Generate Structured Profile (`POST /api/v1/profile/generate`)
**Request Body (`GenerateProfileRequest`):**
```json
{
  "candidate_id": "8f8b056e-8ff5-4e08-bf2b-2321287b47b8",
  "raw_resume_text": "Monish Pandian... Worked at Tech Corp... Skills: Python, FastAPI..."
}
```

**Response Body (`GenerateProfileResponse`):**
```json
{
  "candidate_id": "8f8b056e-8ff5-4e08-bf2b-2321287b47b8",
  "profile": {
    "skills": ["Python", "FastAPI", "PostgreSQL", "LangGraph"],
    "projects": [
      {
        "title": "AI HR Platform",
        "description": "Multi-agent interview system.",
        "technologies": ["FastAPI", "Ollama"]
      }
    ],
    "experience": [
      {
        "company": "Tech Corp",
        "role": "Software Developer",
        "duration": "2 years"
      }
    ],
    "education": [
      {
        "degree": "B.E. Computer Science",
        "school": "Tech University"
      }
    ],
    "certifications": ["AWS Developer Associate"]
  }
}
```

---

## 📅 Monish P's Candidate Profile Implementation Checklist

- [ ] **Day 1: Setup & Mock Endpoint**
  - Create `main.py` in `backend/agents/candidate_profile/`.
  - Expose the `/api/v1/profile/generate` endpoint returning mock profile JSON.
- [ ] **Day 2: Structured Output Generation**
  - Write LLM prompt using standard structured outputs (Pydantic models / Json Schema mode) calling the remote Linux LLM server.
  - Instruct the model to extract and map data fields to the profile JSON model.
- [ ] **Day 3: Database Storage Integration**
  - Write database insertion logic to save the candidate profile JSON in the database (linked to `candidate_id` and the current active interview session).
- [ ] **Day 4: Integration with screening**
  - Connect with Sabareesh's output data structure to verify clean transition from screen → profile.
