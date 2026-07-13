# 📄 Sabareesh — Resume Screening Agent

## 📋 Responsibilities
You manage CV processing and initial screening. You extract data from PDF files and evaluate them against Job Descriptions.

1. **PDF/Doc Ingestion**: Accept resume file uploads (`python-multipart`).
2. **Text Extraction**: Parse raw text, structural fields, and tables from PDFs using `docling` or `pypdf`.
3. **ATS Scoring**: Compare parsed resume text against a Job Description using the remote model server to calculate match percentage.
4. **Skills/Gap Analysis**: Identify candidate's matching skills and critical gaps.
5. **Accept/Reject Routing**: Route candidates based on scores (e.g. ATS Score >= 60 = Accepted).
6. **Workflow Monitoring Coordinator**: Partner with Santhosh to monitor the overall project task progression, ensuring developers update their markdown checklists daily.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: `docling`, `pypdf`
* **Model Server**: Connection to the remote Linux GPU server running LLM inference.
* **Coordination**: GitHub Projects / task tracking

---

## 🔌 API Endpoint Checklist
* [ ] `POST /api/v1/resume/screen` – Upload PDF CV and match against `jd_text`.

---

## 📅 Your Weekly Milestones

- [ ] **Day 1: Setup, Mock Uploads & Workflow Sync**
  - Create a FastAPI service in `backend/agents/resume_screening/`.
  - Expose `/screen` route taking file and returning a mock accept/reject status with ATS score.
  - Coordinate with Santhosh to review the Day 1 milestones for all team members.
- [ ] **Day 2: Ingest & PDF Text Extraction**
  - Implement PDF parsing logic. Integrate a fast parser (`pypdf`) first, then layer `docling` for extracting tables.
- [ ] **Day 3: Remote LLM Grading Prompt**
  - Connect to the central Linux model server (`MODEL_SERVER_URL` in environment).
  - Draft the prompt to analyze resume matches and outputs JSON formats.
- [ ] **Day 4: Integration with State**
  - Verify that your output passes raw text to Monish P's Candidate Profile service.
