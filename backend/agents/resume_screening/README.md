# 📄 Resume Screening Agent
**Developer:** Sabareesh

## 📋 Responsibilities
You are responsible for the initial ingestion and scoring of the candidate's CV/Resume:
1. **Resume Ingestion**: Accept PDF/DOCX file uploads.
2. **Text Parsing (OCR / Docling)**: Extract raw text, structured tables, and sections from PDF documents.
3. **ATS Scoring & JD Matching**: Compare the parsed text against a specific Job Description (JD) to evaluate match percentage, key skill gaps, and score ATS fit.
4. **Accept/Reject Routing**: Output status based on threshold (e.g., score >= 60 = Accepted).

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: `docling` (or simple OCR if docling is slow), `pypdf`, `python-multipart` (for file uploads)
* **AI Model Endpoint**: Local LLM server running on the remote Linux GPU server.

## 🔌 API Schema Contracts

### 1. Upload & Screen Resume (`POST /api/v1/resume/screen`)
**Request (Form Data):**
* `file`: Uploaded PDF File
* `jd_text`: String (The text of the Job Description to match against)

**Response Body (`ScreenResponse`):**
```json
{
  "ats_score": 78.5,
  "status": "Accepted",
  "match_reasons": [
    "Candidate has strong FastAPI experience",
    "Candidate possesses 3+ years in Python development"
  ],
  "skill_gaps": [
    "Missing Kubernetes experience",
    "No explicit Milvus database mention"
  ],
  "raw_text": "extracted resume text goes here..."
}
```

---

## 📅 Sabareesh's Implementation Checklist

- [ ] **Day 1: Setup & Mock Endpoint**
  - Create `main.py` inside `backend/agents/resume_screening/`.
  - Expose a mock router accepting form file upload and returning a structured `ScreenResponse` mock JSON.
- [ ] **Day 2: PDF Parsing Integration**
  - Implement PDF parsing logic. Start with a fast parser like `pypdf` or `pdfplumber` first, then add `docling` or `easyocr`/Tesseract OCR if advanced parsing is needed.
- [ ] **Day 3: LLM Evaluation Prompting**
  - Connect to the central Linux model server (e.g. `MODEL_SERVER_URL` environment variable).
  - Write a prompt to parse the raw resume text against the Job Description and return a JSON containing the score, match reasons, and skill gaps.
- [ ] **Day 4: Integration testing**
  - Validate file upload endpoint using Postman or python script, making sure parsing works smoothly on Linux-style file directories.
