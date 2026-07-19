# M2 Resume Ingestion & Screening Agent — Implementation Walkthrough

## Executive Summary

The **M2 Resume Ingestion & Screening Agent** has undergone a comprehensive production hardening and enhancement effort across **Phases 1 through 6**. The service is now a high-performance, resilient, and secure Document Intelligence microservice that ingests resumes (PDF, DOCX, TXT, images), extracts structured candidate profiles, performs resume quality analysis, and evaluates ATS alignment against Job Descriptions with remote GPU LLM scoring and deterministic fallbacks.

All **100 unit and integration tests** in the test suite pass cleanly (100 passed in 2.01s).

---

## Complete Phase-by-Phase Accomplishments

### Phase 1: Performance & Pipeline Resilience
- **Threadpool Offloading**: Converted synchronous CPU-bound file validation, parsing, and extraction operations to non-blocking execution using astapi.concurrency.run_in_threadpool.
- **Parallel Analyzer Execution**: Executed QualityAnalyzer, GrammarAnalyzer, and ReadabilityAnalyzer concurrently via syncio.gather on threadpools, reducing overall latency.
- **Prometheus Metrics**: Instrumentated core operational metrics:
  - SCREENING_TOTAL (counter by routing status)
  - ATS_SCORE_HISTOGRAM (score distribution)
  - SCREENING_DURATION (latency distribution)
  - ACTIVE_REQUESTS (gauge for in-flight requests)
  - EXTRACTION_CONFIDENCE (confidence tracking)
  - OCR_USAGE (OCR engine usage breakdown)

### Phase 2: Extraction Quality & Field Validator Hardening
- **Skill Taxonomy Expansion**: Expanded taxonomy to 750+ categorized skills (	echnical, soft, 	ools, rameworks, languages, databases, cloud, devops).
- **Education & Date Extraction**: Enhanced education date parsing to extract ISO dates, YYYY-MM formats, degree titles, and field of study.
- **Field Validators**: Integrated email-validator, phonenumbers, and URL/date validation directly into CandidateProfile validation methods.
- **Phone Region Configuration**: Configured default phone parsing region (IN) with fallback handling for international formats.

### Phase 3: ATS & Scoring Engine Hardening
- **Resume-Aware Grammar Analyzer**: Implemented BULLET_CHARS checking to prevent bullet points from penalizing sentence consistency scores. Loaded 209 common technical/general misspellings from data/common_misspellings.json.
- **ATS LLM Prompt Rubric**: Updated ATSService system prompt with a 5-tier scoring rubric (90-100 Exceptional, 75-89 Strong, 60-74 Moderate, 40-59 Weak, 0-39 Poor), explicit mandatory vs. preferred skill classification rules, and 3 varied prompt examples.
- **Anti-Pattern Elimination**: Removed object.__setattr__ calls in ts_service.py by adding skill_gap: Optional[dict] = Field(default=None) directly to the ATSScore Pydantic model.
- **Readability Deduplication**: Removed redundant _calculate_readability from ATSService and injected scores directly from ReadabilityAnalyzer.
- **Typed Analyzer Returns**: Refactored QualityAnalyzer, GrammarAnalyzer, and ReadabilityAnalyzer to return strongly-typed Pydantic models (ResumeQualityAnalysis, GrammarAnalysis, ReadabilityAnalysis), eliminating over 50 lines of manual dictionary unpacking in ScreeningService.

### Phase 4: Parser & OCR Hardening
- **PyMuPDF Layout & Table Extraction**: Replaced page.get_text("text") with page.get_text("blocks") sorted by (y0, x0) coordinates for proper reading order. Added table extraction via page.find_tables() formatted as pipe-delimited text (cell1 | cell2), populating structured LayoutRegion objects.
- **Context Manager**: Replaced manual doc.open() / doc.close() calls with with pymupdf.open(...) as doc: to prevent file handle leaks during parse failures.
- **OCR Timeout**: Added ocr_timeout_seconds: int = 30 setting and passed 	imeout=self.timeout to pytesseract.image_to_string and image_to_data calls.
- **Memory-Bounded OCR**: Implemented page-by-page PDF-to-image conversion using pdfinfo_from_path and irst_page=n, last_page=n with explicit image cleanup (del images + gc.collect()), keeping memory usage bounded per page.

### Phase 5: Observability & Security
- **OpenTelemetry Spans**: Added tracer esume_ingestion.screening with root span screen_resume and child spans (ile_validation, document_parsing, structured_extraction, quality_analysis, ts_scoring). Recorded span attributes equest_id, ilename, and mime_type.
- **Request ID Propagation**: Added equest_id parameter to ModelClient.chat_completion() and propagated X-Request-ID HTTP header through to remote GPU model server endpoints.
- **Rate Limiting**: Added slowapi rate limiting (@limiter.limit("10/minute")) on /v1/parse and /api/v1/resume/screen endpoints with HTTP 429 error handler.
- **Temporary File Security**: Enforced owner-only read/write permissions (os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)) on temporary files and guaranteed cleanup inside inally blocks.
- **Frontend Mount Removal**: Removed static frontend directory mounting from Agent 2 backend service to maintain microservice boundary.

### Phase 6: Testing & Cleanup
- **Comprehensive Unit & Integration Test Suite**:
  - 	ests/unit/test_parsers.py: PyMuPDF, TXT, and DOCX parser validation.
  - 	ests/unit/test_ocr.py: OcrDetector and TesseractOcr timeout & availability checks.
  - 	ests/integration/test_screening_pipeline.py: Full end-to-end PDF screening pipeline verification.
  - 	ests/unit/test_model_client.py: Async LLM HTTP client retries, timeouts, and header propagation.
- **Dead Code Cleanup**: Deleted unused src/resume_ingestion/models/enums.py and empty src/resume_ingestion/utils/ directory.

---

## Verification & Test Results

The test suite was executed across all components:

`ash
.venv\Scripts\python.exe -m pytest tests/ -v --tb=short
`

**Output Summary:**
`
================ 100 passed in 2.01s ================
`

Key verified behaviors:
1. **PyMuPDF Layout Parsing**: Correctly orders multi-column text and extracts tables into pipe-delimited format.
2. **Grammar Score Accuracy**: Bullet points no longer lower capitalization or sentence structure scores.
3. **Pydantic Model Safety**: ATSScore.skill_gap populated without object.__setattr__.
4. **Resilience & Fallback**: Deterministic ATS fallback engine executes cleanly if remote model server is unavailable.
5. **Security & Rate Limiting**: Temporary files restricted to owner-only permissions and cleaned up immediately after processing. Rate limiter actively protects endpoint abuse.

---

## System Architecture & Flow

`mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as FastAPI (routes.py)
    participant SVC as ScreeningService
    participant PARSE as PyMuPDF / Docling / OCR
    participant EXT as ProfileAssembler
    participant VAL as Quality / Grammar / Readability
    participant ATS as ATSService
    participant LLM as Remote GPU Model Server

    Client->>API: POST /api/v1/resume/screen (File + JD Text)
    API->>API: Apply Rate Limit (10/min) & Set Permissions (0o600)
    API->>SVC: screen(file_path, filename, req)
    
    rect rgb(240, 248, 255)
        note right of SVC: OpenTelemetry Root Span: screen_resume
        SVC->>PARSE: validate_file & parse (blocks + tables)
        SVC->>EXT: assemble(ParseResult) -> CandidateProfile
        SVC->>VAL: Parallel gather (Quality, Grammar, Readability)
        SVC->>ATS: score(profile, resume_text, jd_text)
        alt LLM Enabled & Reachable
            ATS->>LLM: chat_completion(X-Request-ID)
            LLM-->>ATS: JSON Rubric Evaluation (ats_score, skill_gap)
        else LLM Unavailable / Timeout
            ATS->>ATS: Deterministic Fallback Engine
        end
    end
    
    SVC-->>API: ScreenResponse (ATS score, gap analysis, routing)
    API-->>Client: 200 OK (ScreenResponse)
