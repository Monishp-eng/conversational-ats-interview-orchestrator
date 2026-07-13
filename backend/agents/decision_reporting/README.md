# 📊 Decision, Dashboard & Email Agent
**Developer:** Santhosh (Project Manager)

## 📋 Responsibilities
You are responsible for generating the final candidate report card, rendering dashboard metrics, and sending out automated recruitment emails:
1. **Report Aggregation**: Fetch the CV score, Technical evaluation score, Coding assessment results, Soft-skills details, and Integrity checks.
2. **Final Recommendation**: Run the LLM decision model to make a structured candidate recommendation: **Hire**, **Strong Hire**, **Hold**, or **Reject**.
3. **Email Notification**: Construct and send automated email templates to the candidate (thank you / status) and recruiter (detailed report card).
4. **Dashboard API**: Expose analytical endpoints to display overall hiring metrics, individual reports, and performance charts.

## 🛠️ Tech Stack
* **Framework**: FastAPI (Python 3.11)
* **Libraries**: Jinja2 (for rendering HTML report pages & emails), matplotlib/seaborn (to pre-render candidate scoring graphs), SMTP / Resend API (for emailing).
* **Model Server**: Central Linux LLM server (via `MODEL_SERVER_URL` for synthesis).

## 🔌 API Schema Contracts

### 1. Compile Final Report & Decision (`POST /api/v1/report/generate`)
**Request Body (`GenerateReportRequest`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c"
}
```
**Response Body (`GenerateReportResponse`):**
```json
{
  "session_id": "s7b8c901-44ab-45e0-91a0-381c8b7c7b8c",
  "final_decision": "Hire",
  "overall_score": 82.3,
  "scores": {
    "resume_score": 78.5,
    "technical_score": 85.0,
    "coding_score": 95.0,
    "communication_score": 75.0,
    "integrity_score": 90.0
  },
  "summary": "Candidate exhibits exceptional practical coding skills and strong technical knowledge of FastAPI. Communication is adequate. Integrity triggers were minimal.",
  "report_url": "http://minio-server/reports/report_s7b8c901.pdf",
  "email_sent_to_candidate": true
}
```

---

## 📅 Santhosh's Decision & Dashboard Implementation Checklist

- [ ] **Day 1: Setup & Mocking**
  - Create `main.py` in `backend/agents/decision_reporting/`.
  - Expose `/api/v1/report/generate` returning mock scoring and report details.
- [ ] **Day 2: Report Aggregator SQL**
  - Query PostgreSQL to load the complete evaluation logs from Akshya, Shaylaja, Ist, and Sabareesh.
- [ ] **Day 3: LLM Synthesis Prompt**
  - Construct a decision prompt containing all candidate performance vectors.
  - Instruct the model to summarize strengths, weaknesses, and recommend a hiring decision.
- [ ] **Day 4: PDF Report Generation**
  - Render an HTML template with Jinja2 and convert it to PDF (e.g. using `pdfkit` or `weasyprint`) showing radar charts of the scores.
  - Upload it to local storage.
- [ ] **Day 5: Email Automation**
  - Implement a basic SMTP/Resend API email sender template to notify candidates and recruiter dashboard endpoints.
