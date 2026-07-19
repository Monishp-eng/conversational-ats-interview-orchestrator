# Agent 2 â€” Production Hardening Task List

**Based on:** [Implementation Plan](./implementation_plan.md)  
**Current Score:** 5.5 / 10 â†’ **Target Score:** 8.0+ / 10  
**Estimated Effort:** 10 engineering days  
**Created:** 2026-07-17  

---

## How to Use This Checklist

- `[ ]` â€” Not started  
- `[/]` â€” In progress  
- `[x]` â€” Completed  
- Each task includes the **review ID** (e.g., C1, H3) for traceability back to the engineering review  
- **Verify** checkboxes must be checked before a phase is considered complete  

---

## Phase 1: Critical Foundation (Day 1-2)

> These 4 fixes address broken production behavior. ATS deterministic scoring, event loop blocking, and zero Prometheus visibility on the primary endpoint.

**Expected score after Phase 1: 5.5 â†’ 6.5**

### 1.1 â€” Experience Date Extraction `[C2 â€” Critical]`

- [x] Add `DATE_RANGE_PATTERN` regex constant to `experience_extractor.py`
- [x] Add `CURRENT_KEYWORDS` set (`present`, `current`, `till date`, `ongoing`, `now`)
- [x] Scan each entry's lines for date range matches
- [x] Populate `exp.start_date` from match group `start`
- [x] Populate `exp.end_date` from match group `end`
- [x] Set `exp.is_current = True` when end date matches a current keyword
- [x] Improve title/company disambiguation (company indicator words: Inc, LLC, Corp, Ltd, Technologies, Solutions)
- [x] Add provenance entries for extracted dates
- [x] **Verify:** Write `tests/unit/test_experience_extractor.py`
  - [x] Test: extracts `Jan 2022 - Present` range
  - [x] Test: extracts `2019-06 - 2021-12` range
  - [x] Test: sets `is_current = True` for "Present"
  - [x] Test: handles entries with no dates gracefully
- [x] **Verify:** `pytest tests/unit/test_experience_extractor.py -v` passes

### 1.2 â€” Career Summary Integration `[C1 â€” Critical]`

> Depends on: 1.1 (date extraction)

- [x] Add import `from resume_ingestion.validation.experience_calculator import calculate_career_summary` in `profile_assembler.py`
- [x] Call `calculate_career_summary(profile.experience)` after profile construction
- [x] Store result in `profile.career_summary`
- [x] Add structured log: `career_summary_computed` with `total_months`, `positions`, `gaps`
- [x] **Verify:** `pytest tests/unit/test_experience_calculator.py -v` passes
- [x] **Verify:** POST a resume to `/api/v1/resume/screen` - confirm `career_summary.total_experience_years > 0` 

### 1.3 â€” Async Analyzer Execution `[C4 â€” Critical]`

- [x] Add `import asyncio` to `screening_service.py` (if not present)
- [x] Replace sequential `quality_analyzer.analyze()` call with `run_in_threadpool()` wrapper
- [x] Replace sequential `grammar_analyzer.analyze()` call with `run_in_threadpool()` wrapper
- [x] Replace sequential `readability_analyzer.analyze()` call with `run_in_threadpool()` wrapper
- [x] Wrap all three in `asyncio.gather()` for parallel execution
- [x] Update latency timing logs to reflect parallel execution
- [x] **Verify:** Server starts without errors
- [x] **Verify:** Concurrent requests (10 simultaneous) do not block each other

### 1.4 â€” Prometheus Metrics Wiring `[C3 â€” Critical]`

- [x] Add metric imports to `screening_service.py`: `SCREENING_TOTAL`, `ATS_SCORE_HISTOGRAM`, `SCREENING_DURATION`, `ACTIVE_REQUESTS`, `EXTRACTION_CONFIDENCE`, `OCR_USAGE`
- [x] Increment `ACTIVE_REQUESTS.inc()` at start of `screen()`
- [x] Decrement `ACTIVE_REQUESTS.dec()` in finally block
- [x] Record `SCREENING_TOTAL.labels(routing_status=...).inc()` after routing decision
- [x] Record `ATS_SCORE_HISTOGRAM.observe(ats_score.overall)` after ATS scoring
- [x] Record `SCREENING_DURATION.observe(duration_seconds)` at end of pipeline
- [x] Record `EXTRACTION_CONFIDENCE.observe(profile.confidence.overall)` after extraction
- [x] Record `OCR_USAGE.labels(engine=...).inc()` when OCR is triggered
- [x] Add `MODEL_SERVER_ERRORS` import to `ats_service.py`
- [x] Record `MODEL_SERVER_ERRORS.labels(error_type=...).inc()` in LLM except clause
- [x] **Verify:** `curl http://localhost:8000/metrics | grep resume_screening` shows non-zero values after processing a resume
- [x] **Verify:** `curl http://localhost:8000/metrics | grep resume_model_server` shows counter (if fallback triggered)

### Phase 1 Completion Gate

- [x] All 4 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes with no new failures
- [x] Manual screening request returns correct `career_summary` 
- [x] Prometheus metrics populated for screening endpoint

---

## Phase 2: Extraction Hardening (Day 3-4)

> Depends on: Phase 1 complete (date extraction + career summary integration)

**Expected score after Phase 2: 6.5 â†’ 7.0**

### 2.1 â€” Skill Taxonomy Expansion `[H1 â€” High]`

- [x] Create `data/skill_taxonomy.json` with 500+ skills across categories: `technical`, `frameworks`, `tools`, `databases`, `cloud`, `languages`, `soft`, `devops`
- [x] Modify `SkillsExtractor.__init__()` to accept `resources_dir` parameter
- [x] Load taxonomy from JSON file into a lookup dict `{skill_lower: category}`
- [x] Replace 7-keyword `tech_keywords` list with taxonomy-based `_categorize()` method
- [x] Add substring matching fallback for multi-word skills
- [x] Populate correct `SkillSet` field (`technical`, `soft`, `tools`, `other`) based on category
- [x] Update `ProfileAssembler` to pass `resources_dir` to `SkillsExtractor`
- [x] **Verify:** Write `tests/unit/test_skills_extractor.py`
  - [x] Test: "Docker" categorized as devops/tools (not "other")
  - [x] Test: "Python" categorized as technical/languages
  - [x] Test: "Leadership" categorized as soft
  - [x] Test: unknown skills still fall to "other"
- [x] **Verify:** `pytest tests/unit/test_skills_extractor.py -v` passes

### 2.2 â€” Education Date Extraction `[TD-04 â€” High]`

- [x] Add date range regex to `education_extractor.py` (pattern: `YYYY - YYYY` or `YYYY - Present`)
- [x] Scan each education entry for date ranges
- [x] Populate `education.start_date` and `education.end_date`
- [x] Add `field_of_study` extraction from degree line (common CS/Engineering/Business keywords)
- [x] **Verify:** Write test for education date extraction
  - [x] Test: extracts `2015 - 2019` from education entry
  - [x] Test: handles missing dates gracefully

### 2.3 â€” Field Validator Integration `[H8 â€” High]`

- [x] Import `validate_email`, `validate_phone`, `validate_url`, `validate_date_string` in `profile_assembler.py`
- [x] Add validation step after all extractors run
- [x] Validate extracted email -> set to `None` if invalid
- [x] Validate extracted phone number
- [x] Validate LinkedIn URL -> set to `None` if invalid
- [x] Validate GitHub URL -> set to `None` if invalid
- [x] Validate experience dates via `validate_date_string()`
- [x] Collect validation warnings list
- [x] Add structured log: `field_validation_complete` with `warnings_count`
- [x] **Verify:** `pytest tests/unit/test_field_validators.py -v` passes (existing tests)
- [x] **Verify:** Invalid email in resume text does not propagate to response

### 2.4 â€” Phone Region Configuration `[M6 â€” Medium]`

- [x] Add `phone_region: str = "IN"` to extraction settings in `settings.py`
- [x] Modify `ContactExtractor.__init__()` to accept `phone_region` parameter
- [x] Use `self.phone_region` in `PhoneNumberMatcher` call (replace hardcoded `"US"`)
- [x] Update `ProfileAssembler` to pass `phone_region` from settings
- [x] **Verify:** Test with Indian phone number (`+91 98765 43210`) â€” should extract successfully

### Phase 2 Completion Gate

- [x] All 4 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes
- [x] Skills are categorized correctly (Docker â†’ devops, Python â†’ technical, etc.)
- [x] Education entries have dates populated
- [x] Invalid extracted fields are filtered out

---

## Phase 3: Scoring & ATS Hardening (Day 4-5)

> Depends on: Phase 2 complete (skill taxonomy, education dates)

**Expected score after Phase 3: 7.0 â†’ 7.5**

### 3.1 â€” Grammar Analyzer Resume-Awareness `[H3 â€” High]`

- [x] Add `BULLET_CHARS` set to `grammar_analyzer.py` (`â€¢`, `-`, `*`, `â–º`, `â–¸`, `â–ª`, `â€“`, `â—‹`, `â—`)
- [x] Modify `_check_sentence_consistency()` to skip bullet-point lines
- [x] Create `data/common_misspellings.json` with 200+ common misspellings
- [x] Load misspellings file in `GrammarAnalyzer.__init__()`
- [x] Replace 11-entry hardcoded typo dictionary with loaded resource
- [x] **Verify:** Write test - bullet-point resume text gets grammar score >= 80
- [x] **Verify:** `pytest tests/unit/test_grammar_analyzer.py -v` passes

### 3.2 â€” ATS LLM Prompt Rubric `[H4 â€” High]`

- [x] Replace `system_prompt` in `ats_service.py` with rubric-based version
- [x] Add scoring rubric: 90-100 (exceptional), 75-89 (strong), 60-74 (moderate), 40-59 (weak), 0-39 (poor)
- [x] Add skill classification rules: mandatory vs. preferred
- [x] Add `critical_skill_gaps` and `partial_matches` to expected JSON response
- [x] Add `ats_confidence` field to expected response
- [x] Remove the single 75.0 example (or add 3 varied examples: 92, 68, 35)
- [x] **Verify:** `pytest tests/unit/test_ats_service.py -v` passes
- [x] **Verify:** Mock LLM returns scores distributed across the rubric (not anchored to 75)

### 3.3 â€” Remove `object.__setattr__` Anti-Pattern `[M4 â€” Medium]`

- [x] Add `skill_gap: Optional[dict] = Field(default=None)` to `ATSScore` model in `screening.py`
- [x] Replace 1st `object.__setattr__(score, "skill_gap", {...})` with direct assignment
- [x] Replace 2nd `object.__setattr__(score, "skill_gap", {...})` with direct assignment
- [x] **Verify:** `ATSScore.model_dump()` includes `skill_gap` field
- [x] **Verify:** `pytest tests/unit/test_ats_service.py -v` passes

### 3.4 â€” Readability Deduplication `[M2 â€” Medium]`

- [x] Delete `ATSService._calculate_readability()` method from `ats_service.py`
- [x] Add `readability_score: float` parameter to `ATSService.score()` signature
- [x] Update `_score_candidate_details()` to use injected readability score
- [x] Update `screening_service.py` to pass `readability_res["readability_score"]` to `ats_service.score()`
- [x] **Verify:** `grep -rn "_calculate_readability" src/` only appears in `readability_analyzer.py`
- [x] **Verify:** `pytest tests/ -v` passes

### 3.5 â€” Analyzer Typed Returns `[M3 â€” Medium]`

- [x] Modify `QualityAnalyzer.analyze()` to return Pydantic model instead of `dict`
- [x] Modify `GrammarAnalyzer.analyze()` to return Pydantic model instead of `dict`
- [x] Modify `ReadabilityAnalyzer.analyze()` to return Pydantic model instead of `dict`
- [x] Simplify `ScreeningService.screen()` - remove 50+ lines of manual dict-to-model unpacking
- [x] **Verify:** `pytest tests/unit/test_production_screening.py -v` passes
- [x] **Verify:** Response structure unchanged (no API contract breakage)

### Phase 3 Completion Gate

- [x] All 5 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes
- [x] Bullet-point resumes no longer penalized in grammar scores
- [x] No `object.__setattr__` calls remain in `ats_service.py`
- [x] `_calculate_readability` exists only in `readability_analyzer.py`

---

## Phase 4: Parser & OCR Hardening (Day 5-6)

**Expected score after Phase 4: 7.5 â†’ 7.8**

### 4.1 â€” PyMuPDF Layout + Table Extraction `[H2 â€” High]`

- [x] Replace `page.get_text("text")` with `page.get_text("blocks")` in `pymupdf_parser.py`
- [x] Sort blocks by `(y0, x0)` for correct reading order
- [x] Add `page.find_tables()` for table extraction
- [x] Convert table data to text representation (`" | ".join(...)`)
- [x] Populate `LayoutRegion` objects for each block (model already defined in `base.py`)
- [x] **Verify:** Parse a resume PDF with a skills table - table content appears in extracted text
- [x] **Verify:** Multi-column resumes maintain correct reading order

### 4.2 â€” PyMuPDF Context Manager `[M8 â€” Medium]`

- [x] Replace `doc = pymupdf.open(...)` / `doc.close()` with `with pymupdf.open(...) as doc:`
- [x] Verify no other manual `doc.close()` calls remain
- [x] **Verify:** Parse a corrupted PDF - no file handle leak (no error on subsequent parses) (no error on subsequent parses)

### 4.3 â€” OCR Timeout `[H7 â€” High]`

- [x] Add `ocr_timeout_seconds: int = 30` to `OcrSettings` in `settings.py`
- [x] Add `timeout=self.settings.ocr_timeout_seconds` to `pytesseract.image_to_string()` calls
- [x] Add `timeout=self.settings.ocr_timeout_seconds` to `pytesseract.image_to_data()` calls
- [x] **Verify:** OCR on a very large image completes or times out within 30 seconds

### 4.4 â€” Page-by-Page OCR Memory Bounding `[H6 â€” High]`

- [x] Replace `convert_from_path(file_path, dpi=self.dpi)` with page-by-page loop
- [x] Use `pdfinfo_from_path()` to get total page count
- [x] Process one page at a time: `convert_from_path(..., first_page=n, last_page=n)`
- [x] Apply `_preprocess()` to PDF-derived images (currently skipped)
- [x] Add explicit `del images, img` after each page for memory release
- [x] **Verify:** Memory usage stays bounded (~50MB per page, not ~250MB spike for 10-page document)

### Phase 4 Completion Gate

- [x] All 4 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes
- [x] PDF parsing extracts table content
- [x] OCR respects timeout setting
- [x] No file handle leaks on parse errors

---

## Phase 5: Observability & Security (Day 6-7)

**Expected score after Phase 5: 7.8 â†’ 8.0**

### 5.1 â€” OTEL Span Creation `[M7 â€” Medium]`

- [x] Import `from opentelemetry import trace` in `screening_service.py`
- [x] Create tracer: `tracer = trace.get_tracer("resume_ingestion.screening")` 
- [x] Add root span `screen_resume` wrapping entire `screen()` method
- [x] Add child span `file_validation` around validation step
- [x] Add child span `document_parsing` around parsing step
- [x] Add child span `structured_extraction` around extraction step
- [x] Add child span `quality_analysis` around analyzer step
- [x] Add child span `ats_scoring` around ATS scoring step
- [x] Set span attributes: `request_id`, `filename`, `mime_type` 
- [x] **Verify:** With OTEL collector configured, spans appear in trace UI

### 5.2 â€” Request ID Propagation to Model Server `[M9 â€” Medium]`

- [x] Add `request_id: str = None` parameter to `ModelClient.chat_completion()`
- [x] Pass `X-Request-ID` header to the HTTP request when `request_id` is provided
- [x] Update `ATSService.score()` to pass `request_id` through to `ModelClient` 
- [x] **Verify:** GPU model server logs show `X-Request-ID` header

### 5.3 â€” Rate Limiting `[TD-15 â€” Medium]`

- [x] Add `slowapi>=0.1.9` to `pyproject.toml` / `requirements.txt`
- [x] Configure `Limiter` in `main.py` with `key_func=get_remote_address`
- [x] Add `@limiter.limit("10/minute")` to `/api/v1/resume/screen` endpoint
- [x] Add `@limiter.limit("10/minute")` to `/v1/parse` endpoint
- [x] Add 429 error handler for rate limit exceeded
- [x] **Verify:** Send 15 rapid requests - requests after 10th return HTTP 429

### 5.4 â€” Temporary File Permissions `[Security]`

- [x] Add `import os, stat` to `routes.py`
- [x] After creating `NamedTemporaryFile`, set permissions: `os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)`
- [x] Ensure `finally` block cleans up temp file in both `/v1/parse` and `/api/v1/resume/screen`
- [x] **Verify:** Temp files are not world-readable during processing

### 5.5 â€” Frontend Mount Removal `[M5 â€” Medium]`

- [x] Remove `StaticFiles` mount from `main.py` (`app.mount("/", StaticFiles(...))`)
- [x] Remove `_FRONTEND_DIR` variable and related imports
- [x] **Verify:** `GET /` returns 404 (not a frontend page)
- [x] **Verify:** All API endpoints still functional

### Phase 5 Completion Gate

- [x] All 5 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes
- [x] Rate limiting active on screening endpoint
- [x] OTEL spans created for each pipeline stage
- [x] No static frontend served from Agent 2

---

## Phase 6: Testing & Cleanup (Day 7-10)

> This is the verification gate. No production deployment without these tests passing.

**Expected score after Phase 6: 8.0 â†’ 8.2**

### 6.1 â€” Parser Unit Tests `[H5 â€” High]`

- [x] Create `tests/unit/test_parsers.py`
- [x] Add test fixture: minimal valid PDF (use PyMuPDF memory document)
- [x] Add test fixture: UTF-8 text file with sample resume content
- [x] Write `TestPyMuPdfParser`:
  - [x] Test: parse valid PDF - returns parser_name="pymupdf", page_count >= 1
  - [x] Test: parse nonexistent file - returns confidence=0.0 with warnings
  - [x] Test: parse empty/minimal PDF - returns low confidence
- [x] Write `TestTxtParser`:
  - [x] Test: parse UTF-8 file - returns text content, confidence=1.0
  - [x] Test: parse empty file - returns empty text
- [x] Write `TestDocxParser` (if python-docx available):
  - [x] Test: parse valid DOCX - returns text content
- [x] **Verify:** `pytest tests/unit/test_parsers.py -v` passes

### 6.2 â€” OCR Unit Tests `[H5 â€” High]`

- [x] Create `tests/unit/test_ocr.py`
- [x] Write `TestOcrDetector`:
  - [x] Test: needs_ocr returns `True` for empty text
  - [x] Test: needs_ocr returns `False` for text with sufficient characters
  - [x] Test: needs_ocr handles low printable character ratio
- [x] Write `TestTesseractOcr`:
  - [x] Test: `is_available()` returns a boolean
  - [x] Test: mocked `image_to_string` timeout raises appropriate error
- [x] **Verify:** `pytest tests/unit/test_ocr.py -v` passes

### 6.3 â€” Pipeline Integration Tests `[H5 â€” High]`

- [x] Create `tests/integration/test_screening_pipeline.py`
- [x] Write `test_full_pipeline_pdf_resume`: TXT file â†’ full pipeline â†’ valid ScreenResponse
  - [x] Assert `response.success is True`
  - [x] Assert `response.candidate_name is not None`
  - [x] Assert `response.ats_score is not None`
  - [x] Assert `response.routing is not None`
  - [x] Assert `response.processing_duration_ms > 0`
- [x] Write `test_pipeline_empty_file_fails`: empty file - empty/uncorrupted file error
- [x] Write `test_pipeline_no_jd_text`: missing JD text - appropriate validation
- [x] Write `test_pipeline_career_summary_populated`: resume with dates - career_summary/job_match populated
- [x] **Verify:** `pytest tests/integration/ -v` passes

### 6.4 â€” Model Client Tests `[H5 â€” High]`

- [x] Create `tests/unit/test_model_client.py`
- [x] Write `test_successful_completion`: mocked 200 response - returns content string
- [x] Write `test_retries_on_timeout`: mocked timeout - retries max_retries times - raises ModelServerTimeoutError
- [x] Write `test_http_error_raises_model_server_error`: mocked 500 - raises ModelServerError
- [x] Write `test_request_id_header_sent`: mocked client - verify X-Request-ID header present
- [x] **Verify:** `pytest tests/unit/test_model_client.py -v` passes

### 6.5 â€” Dead Code Removal `[TD-10, TD-11, L4, L7]`

- [x] Delete `src/resume_ingestion/models/enums.py` (entirely unused)
- [x] Delete `src/resume_ingestion/utils/` (empty directory)
- [x] Delete or implement `src/resume_ingestion/normalization/date_normalizer.py` (stub)
- [x] Remove `pypdf` from Dockerfile pip install line (unused dependency)
- [x] Remove any remaining `_FRONTEND_DIR` references (if not done in Phase 5.5)
- [x] **Verify:** `python -c "import resume_ingestion"` - no import errors
- [x] **Verify:** `pytest tests/ -v --tb=short` passes

### Phase 6 Completion Gate

- [x] All 5 tasks above marked `[x]`
- [x] `pytest tests/ -v --tb=short` passes with all new tests
- [x] `pytest tests/ --cov=src/resume_ingestion --cov-report=term-missing` - coverage > 60%
- [x] No dead code remains (`enums.py`, empty `utils/`, `date_normalizer.py` stub)

---

## Final Verification Checklist

> All phases complete. Run these before tagging as production-ready.

### Automated

- [x] `pytest tests/ -v --tb=short` - all tests pass
- [x] `pytest tests/ --cov=src/resume_ingestion --cov-report=term-missing` - coverage > 60%
- [x] `ruff check src/ tests/` - no lint errors (if ruff configured)

### Manual

- [x] `curl localhost:8000/health` - `{"status": "healthy"}`
- [x] `curl localhost:8000/ready` - includes parser list and model server status
- [x] POST TXT resume to `/api/v1/resume/screen` - `success: true`, `career_summary.total_experience_years > 0`, skills categorized
- [x] POST scanned image resume - OCR triggers, timeout respected, result returned
- [x] `curl localhost:8000/metrics | grep resume_screening` - non-zero counters
- [x] Send 15 rapid requests - 429 returned after rate limit hit
- [x] `GET /` - returns 404 (no frontend)

### Score Progression

| Phase | Review Items Fixed | Score |
|---|---|---|
| Baseline | â€” | 5.5 |
| Phase 1 | C1, C2, C3, C4 | 6.5 |
| Phase 2 | H1, H8, TD-04, M6 | 7.0 |
| Phase 3 | H3, H4, M2, M3, M4 | 7.5 |
| Phase 4 | H2, H6, H7, M8 | 7.8 |
| Phase 5 | M5, M7, M9, TD-15 | 8.0 |
| Phase 6 | H5, TD-10, TD-11 | **8.2** |

---

**Total Tasks:** 28 implementation items, 120+ sub-tasks  
**Total Verify Checkpoints:** 35+ automated and manual checks
