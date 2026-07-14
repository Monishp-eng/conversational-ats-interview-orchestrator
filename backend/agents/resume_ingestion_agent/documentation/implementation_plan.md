# M2 Resume Ingestion Agent — Implementation Plan

## Overview

Build a production-grade Document Intelligence microservice that accepts resumes (PDF, DOCX, TXT), extracts structured information through a multi-stage pipeline, and outputs a normalized `CandidateProfile` with confidence scores, provenance tracking, and a quality report.

**Scope boundary**: This service performs ONLY resume understanding and structured extraction. It does NOT perform scoring, ranking, matching, screening, or any evaluation.

---

## Project Structure

```
resume-ingestion-agent/
├── pyproject.toml                          # Project metadata, dependencies
├── Dockerfile                              # Multi-stage production container
├── docker-compose.yml                      # Local dev with Prometheus + Jaeger
├── .env.example                            # Environment variable template
├── Makefile                                # Dev workflow commands
├── README.md                               # Project documentation
│
├── src/
│   └── resume_ingestion/
│       ├── __init__.py
│       ├── main.py                         # FastAPI app factory + lifespan
│       │
│       ├── api/                            # HTTP layer (thin)
│       │   ├── __init__.py
│       │   ├── router.py                   # Upload + health endpoints
│       │   ├── dependencies.py             # FastAPI DI providers
│       │   └── middleware.py               # Request ID, timing, error handling
│       │
│       ├── models/                         # Pydantic schemas (zero logic)
│       │   ├── __init__.py
│       │   ├── candidate_profile.py        # CandidateProfile v1 schema
│       │   ├── quality_report.py           # Ingestion quality report
│       │   ├── provenance.py               # Field provenance metadata
│       │   ├── confidence.py               # Confidence score models
│       │   ├── requests.py                 # API request models
│       │   └── responses.py               # API response wrappers
│       │
│       ├── services/                       # Business logic orchestration
│       │   ├── __init__.py
│       │   ├── ingestion_pipeline.py       # Main pipeline orchestrator
│       │   └── file_validator.py           # Upload validation service
│       │
│       ├── parsers/                        # Document text extraction
│       │   ├── __init__.py
│       │   ├── base.py                     # Abstract parser interface
│       │   ├── docling_parser.py           # Primary: Docling parser
│       │   ├── pypdf_parser.py             # Fallback: pypdf parser
│       │   ├── docx_parser.py              # DOCX: python-docx parser
│       │   ├── txt_parser.py              # TXT: plain text parser
│       │   └── orchestrator.py             # Parser selection + fallback chain
│       │
│       ├── ocr/                            # OCR subsystem
│       │   ├── __init__.py
│       │   ├── base.py                     # Abstract OCR interface
│       │   ├── tesseract_ocr.py            # Tesseract OCR backend
│       │   ├── docling_ocr.py             # Docling OCR fallback
│       │   └── ocr_detector.py             # Detect when OCR is needed
│       │
│       ├── extraction/                     # Structured information extraction
│       │   ├── __init__.py
│       │   ├── section_detector.py         # Section header detection
│       │   ├── contact_extractor.py        # Name, email, phone, links
│       │   ├── education_extractor.py      # Education entries
│       │   ├── experience_extractor.py     # Work experience entries
│       │   ├── skills_extractor.py         # Skills extraction
│       │   ├── projects_extractor.py       # Projects extraction
│       │   ├── certifications_extractor.py # Certifications
│       │   ├── languages_extractor.py      # Languages
│       │   ├── publications_extractor.py   # Publications
│       │   ├── achievements_extractor.py   # Achievements
│       │   ├── volunteer_extractor.py      # Volunteer experience
│       │   └── profile_assembler.py        # Assemble CandidateProfile
│       │
│       ├── normalization/                  # Data normalization
│       │   ├── __init__.py
│       │   ├── date_normalizer.py          # Date format normalization
│       │   ├── skill_normalizer.py         # Skill canonicalization
│       │   ├── education_normalizer.py     # Degree name normalization
│       │   ├── company_normalizer.py       # Company name normalization
│       │   └── text_normalizer.py          # General text cleanup
│       │
│       ├── validation/                     # Data validation
│       │   ├── __init__.py
│       │   ├── field_validators.py         # Email, phone, date validators
│       │   ├── consistency_validators.py   # Cross-field consistency
│       │   └── experience_calculator.py    # Deterministic experience calc
│       │
│       ├── confidence/                     # Confidence scoring
│       │   ├── __init__.py
│       │   └── confidence_scorer.py        # Field/section/overall confidence
│       │
│       ├── observability/                  # Logging, metrics, tracing
│       │   ├── __init__.py
│       │   ├── logging.py                  # structlog configuration
│       │   ├── metrics.py                  # Prometheus metrics registry
│       │   └── tracing.py                  # OpenTelemetry setup
│       │
│       ├── config/                         # Application configuration
│       │   ├── __init__.py
│       │   └── settings.py                 # pydantic-settings Settings class
│       │
│       └── utils/                          # Shared utilities
│           ├── __init__.py
│           ├── hashing.py                  # SHA-256 file hashing
│           └── mime.py                     # MIME type detection
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                         # Shared fixtures
│   ├── unit/                               # Unit tests
│   │   ├── __init__.py
│   │   ├── test_file_validator.py
│   │   ├── test_date_normalizer.py
│   │   ├── test_skill_normalizer.py
│   │   ├── test_education_normalizer.py
│   │   ├── test_contact_extractor.py
│   │   ├── test_experience_calculator.py
│   │   ├── test_field_validators.py
│   │   ├── test_section_detector.py
│   │   └── test_confidence_scorer.py
│   ├── integration/                        # Integration tests
│   │   ├── __init__.py
│   │   ├── test_ingestion_pipeline.py
│   │   ├── test_parser_orchestrator.py
│   │   └── test_api_endpoints.py
│   ├── evaluation/                         # Evaluation suite (50+ resumes)
│   │   ├── __init__.py
│   │   ├── test_evaluation.py
│   │   ├── evaluate_metrics.py             # F1, precision, recall
│   │   └── ground_truth/                   # Ground truth annotations
│   │       └── README.md
│   └── fixtures/                           # Test resume samples
│       ├── single_column.pdf
│       ├── two_column.pdf
│       ├── scanned.pdf
│       ├── latex_resume.pdf
│       ├── canva_resume.pdf
│       ├── academic_cv.pdf
│       ├── industry_cv.pdf
│       ├── sample.docx
│       ├── sample.txt
│       ├── empty.pdf
│       ├── corrupted.pdf
│       └── README.md
│
├── data/                                   # Reference data
│   ├── skill_aliases.json                  # Skill canonicalization map
│   ├── degree_aliases.json                 # Degree normalization map
│   ├── company_aliases.json                # Company normalization map
│   └── section_headers.json                # Section header patterns
│
└── scripts/
    ├── generate_test_resumes.py            # Generate synthetic test resumes
    └── run_evaluation.py                   # Run evaluation suite
```

---

## Proposed Changes

### Component 1: Configuration & Settings

#### [NEW] [pyproject.toml](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/pyproject.toml)

Project metadata with all dependencies:

| Category | Packages |
|----------|----------|
| Core | `fastapi[standard]`, `uvicorn[standard]`, `python-multipart` |
| Parsing | `docling`, `pypdf`, `python-docx` |
| OCR | `pytesseract`, `Pillow`, `pdf2image` |
| Validation | `pydantic>=2.0`, `pydantic-settings>=2.0`, `email-validator` |
| Logging | `structlog` |
| Metrics | `prometheus-client`, `prometheus-fastapi-instrumentator` |
| Tracing | `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi` |
| Utils | `python-magic-bin` (Windows) / `python-magic` (Linux), `phonenumbers` |
| Test | `pytest`, `pytest-asyncio`, `httpx`, `pytest-cov` |

---

### Component 2: Pydantic Models

#### [NEW] [candidate_profile.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/models/candidate_profile.py)

Versioned schema (`schema_version: str = "1.0.0"`) with these top-level sections:

```python
class CandidateProfile(BaseModel):
    schema_version: str = "1.0.0"
    parser_version: str
    extraction_version: str
    profile_id: str                           # UUID
    file_hash: str                            # SHA-256

    metadata: DocumentMetadata                # file info, timestamps
    personal_info: PersonalInfo               # name, summary
    contact_info: ContactInfo                 # email, phone, location, links
    education: list[Education]
    experience: list[Experience]
    projects: list[Project]
    skills: SkillSet                          # categorized skills
    certifications: list[Certification]
    languages: list[Language]
    achievements: list[Achievement]
    publications: list[Publication]
    volunteer_experience: list[VolunteerExperience]

    career_summary: CareerSummary             # total experience, gaps, overlaps
    confidence: ExtractionConfidence          # field/section/overall
    provenance: dict[str, FieldProvenance]    # per-field source tracking
    quality_report: QualityReport             # processing quality metrics
```

Key sub-models:

| Model | Fields |
|-------|--------|
| `Experience` | company, title, location, start_date, end_date, is_current, duration_months, description, technologies |
| `Education` | institution, degree, field_of_study, start_date, end_date, gpa, honors |
| `SkillSet` | technical, soft, tools, frameworks, languages, databases, cloud, other |
| `FieldProvenance` | page, section, char_start, char_end, bbox, parser_used, ocr_used, extraction_method |
| `ExtractionConfidence` | overall, per_field: dict[str, float], per_section: dict[str, float] |

> [!IMPORTANT]
> All date fields use `Optional[str]` in ISO format (`YYYY-MM-DD` or `YYYY-MM`). No `datetime` objects — downstream services handle interpretation.

---

#### [NEW] [quality_report.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/models/quality_report.py)

```python
class QualityReport(BaseModel):
    processing_duration_ms: float
    parser_selected: str
    ocr_used: bool
    ocr_engine: Optional[str]
    pages_processed: int
    sections_detected: list[str]
    sections_missing: list[str]
    extraction_completeness: float            # 0.0–1.0
    validation_warnings: list[ValidationWarning]
    field_extraction_summary: dict[str, str]  # field → "extracted" | "missing" | "low_confidence"
```

---

### Component 3: Upload & Validation

#### [NEW] [file_validator.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/services/file_validator.py)

Validates uploads before entering the pipeline:

| Check | Implementation |
|-------|---------------|
| MIME type | `python-magic` header-based detection (not extension) |
| File size | Configurable max (default 10 MB) |
| Empty file | Reject zero-byte files |
| Corrupted PDF | Attempt `pypdf.PdfReader`; catch exceptions |
| Corrupted DOCX | Attempt `docx.Document`; catch exceptions |
| Duplicate detection | SHA-256 hash comparison against in-memory LRU cache |
| Unsupported type | Reject with descriptive error listing supported types |

Returns a `FileValidationResult` with status, errors, detected MIME type, and file hash.

---

#### [NEW] [router.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/api/router.py)

Three endpoints:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `POST /api/v1/resume/parse` | POST | Accept file upload, return `CandidateProfile` |
| `GET /api/v1/health` | GET | Health check (liveness) |
| `GET /api/v1/health/ready` | GET | Readiness check (parser availability) |

The parse endpoint accepts `multipart/form-data`, validates the upload, runs the pipeline, and returns the full `CandidateProfile` JSON. All errors return structured JSON responses (never raw 500s).

---

### Component 4: Parser Orchestration

#### [NEW] [base.py (parsers)](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/parsers/base.py)

```python
class ParseResult(BaseModel):
    text: str
    pages: list[PageContent]          # per-page text + metadata
    parser_name: str
    confidence: float
    ocr_used: bool
    layout_regions: list[LayoutRegion]  # detected content regions

class BaseParser(ABC):
    @abstractmethod
    async def parse(self, file_path: Path, mime_type: str) -> ParseResult: ...
    @abstractmethod
    def supports(self, mime_type: str) -> bool: ...
```

#### [NEW] [orchestrator.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/parsers/orchestrator.py)

Fallback chain logic:

```
PDF files:
  1. Docling → if text extraction confidence ≥ 0.5 → use result
  2. pypdf fallback → if extracted text length > threshold → use result
  3. OCR fallback → Tesseract (primary) → Docling OCR (secondary)

DOCX files:
  1. python-docx parser (always)

TXT files:
  1. Direct text read with encoding detection
```

The orchestrator logs which parser was selected and why, and records this in provenance.

#### [NEW] [docling_parser.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/parsers/docling_parser.py)

Uses `docling.document_converter.DocumentConverter` with:
- `PdfFormatOption` configured with `TesseractOcrOptions` as OCR backend
- Layout analysis enabled for column detection
- Returns structured text with layout regions preserved

#### [NEW] [pypdf_parser.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/parsers/pypdf_parser.py)

Lightweight fallback using `pypdf.PdfReader`. Extracts text page-by-page. Detects low/no text content to trigger OCR fallback.

#### [NEW] [docx_parser.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/parsers/docx_parser.py)

Uses `python-docx` to extract paragraphs, tables, and formatting. Preserves section structure through heading styles.

---

### Component 5: OCR Subsystem

#### [NEW] [ocr_detector.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/ocr/ocr_detector.py)

Heuristics to detect when OCR is needed:
- Text length per page below threshold (< 50 chars)
- High ratio of non-printable characters
- PDF contains only image XObjects (no text stream)
- pypdf extraction yields empty/garbage output

#### [NEW] [tesseract_ocr.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/ocr/tesseract_ocr.py)

Uses `pytesseract` + `pdf2image` to:
1. Convert PDF pages to images
2. Run Tesseract with `--psm 6` (uniform block) or `--psm 3` (auto)
3. Return per-page OCR text with confidence scores

---

### Component 6: Section Detection & Extraction

#### [NEW] [section_detector.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/extraction/section_detector.py)

Pattern-based section detection using a comprehensive header dictionary loaded from `data/section_headers.json`:

```json
{
  "experience": ["experience", "work experience", "professional experience", "employment history", "work history", "career history"],
  "education": ["education", "academic background", "educational qualifications", "academic qualifications"],
  "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "tools & technologies"],
  "projects": ["projects", "personal projects", "academic projects", "key projects"],
  ...
}
```

Detection algorithm:
1. Split text into lines
2. Identify candidate header lines (short lines, often uppercase or bold in source)
3. Match against known patterns (case-insensitive, fuzzy)
4. Segment text between headers into sections
5. Handle edge cases: no headers detected → treat entire text as unstructured

#### [NEW] Contact, Education, Experience, Skills, Projects extractors

Each extractor follows the same pattern:
1. Receive section text + provenance context
2. Apply regex/deterministic extraction first
3. Return structured data with per-field confidence

Key extraction strategies:

| Extractor | Strategy |
|-----------|----------|
| **Contact** | Regex for email (`[\w.]+@[\w.]+`), phone (`phonenumbers` lib), URL patterns for LinkedIn/GitHub/portfolio |
| **Education** | Pattern matching for degree keywords, institution names, GPA patterns, date ranges |
| **Experience** | Detect company/title/date patterns, bullet point grouping, technology mentions |
| **Skills** | Comma/pipe/bullet splitting, keyword matching against known skill database |
| **Projects** | Title + description + tech stack pattern matching |

---

### Component 7: Normalization Pipeline

#### [NEW] [date_normalizer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/normalization/date_normalizer.py)

Handles all common resume date formats → ISO output:

| Input | Output |
|-------|--------|
| `Jan 2023` | `2023-01` |
| `January 2023` | `2023-01` |
| `01/2023` | `2023-01` |
| `2023` | `2023` |
| `Present` / `Current` / `Till Date` | `present` |
| `2023-01-15` | `2023-01-15` |
| `Mar 2021 - Dec 2023` | start: `2021-03`, end: `2023-12` |

Pure deterministic Python — no LLM involvement.

#### [NEW] [skill_normalizer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/normalization/skill_normalizer.py)

Loads `data/skill_aliases.json` — a comprehensive map of ~500+ skill aliases:

```json
{
  "pytorch": "PyTorch",
  "torch": "PyTorch",
  "tensorflow": "TensorFlow",
  "tensor flow": "TensorFlow",
  "nodejs": "Node.js",
  "node js": "Node.js",
  "react js": "React",
  "reactjs": "React",
  "vue js": "Vue.js",
  "vuejs": "Vue.js",
  "mongo db": "MongoDB",
  "postgres": "PostgreSQL",
  ...
}
```

Algorithm: lowercase input → lookup in alias map → return canonical form. Deduplication after canonicalization.

#### [NEW] [education_normalizer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/normalization/education_normalizer.py)

Degree alias map from `data/degree_aliases.json`:

```json
{
  "b.tech": "Bachelor of Technology",
  "btech": "Bachelor of Technology",
  "b.e.": "Bachelor of Engineering",
  "b.sc": "Bachelor of Science",
  "bs": "Bachelor of Science",
  "m.tech": "Master of Technology",
  "ms": "Master of Science",
  "m.sc": "Master of Science",
  "mba": "Master of Business Administration",
  "ph.d": "Doctor of Philosophy",
  "phd": "Doctor of Philosophy",
  ...
}
```

---

### Component 8: Experience Calculator

#### [NEW] [experience_calculator.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/validation/experience_calculator.py)

**100% deterministic Python logic — no LLM arithmetic.**

Calculates:

| Metric | Method |
|--------|--------|
| Per-job duration | `(end_date - start_date)` in months, handle "present" as today |
| Total career duration | Earliest start → latest end |
| Total experience | Sum of non-overlapping employment months |
| Career gaps | Periods between consecutive non-overlapping jobs |
| Overlapping jobs | Detect date range overlaps between positions |

Uses interval merging algorithm for overlap detection:
1. Sort jobs by start date
2. Merge overlapping intervals
3. Sum merged interval durations
4. Gaps = periods between merged intervals

---

### Component 9: Confidence Scoring

#### [NEW] [confidence_scorer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/confidence/confidence_scorer.py)

Produces three levels of confidence:

| Level | Calculation |
|-------|-------------|
| **Field** | Based on extraction method (regex = 0.95, pattern = 0.8, heuristic = 0.6), OCR quality penalty |
| **Section** | Weighted average of field confidences within section |
| **Overall** | Weighted average of section confidences, weighted by section importance |

Factors that reduce confidence:
- OCR was used (−0.15)
- Fallback parser was used (−0.10)
- Missing expected fields (−0.05 per field)
- Ambiguous section boundaries (−0.10)
- Short document (< 200 chars) (−0.20)

---

### Component 10: Validation Layer

#### [NEW] [field_validators.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/validation/field_validators.py)

| Validation | Method |
|------------|--------|
| Email | `email-validator` library |
| Phone | `phonenumbers` library — parse, validate, format to E.164 |
| Dates | Check date is not in future, not before 1950 |
| Employment duration | Flag if single job > 50 years |
| Duplicate education | Detect identical institution+degree pairs |
| URL validity | Parse with `urllib.parse`, check scheme |

All validators return warnings, never throw. Invalid data is kept with a low confidence flag.

---

### Component 11: Observability

#### [NEW] [logging.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/observability/logging.py)

Configure `structlog` with JSON output, bound context (request_id, file_hash), and correlation to OpenTelemetry trace IDs.

#### [NEW] [metrics.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/observability/metrics.py)

Prometheus metrics:

| Metric | Type | Labels |
|--------|------|--------|
| `resume_parse_duration_seconds` | Histogram | parser, status |
| `resume_parse_total` | Counter | status, parser, file_type |
| `resume_ocr_usage_total` | Counter | engine |
| `resume_parser_fallback_total` | Counter | from_parser, to_parser |
| `resume_extraction_confidence` | Histogram | — |
| `resume_sections_detected` | Histogram | — |
| `resume_validation_warnings_total` | Counter | warning_type |

#### [NEW] [tracing.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/observability/tracing.py)

OpenTelemetry with `FastAPIInstrumentor`. Custom spans for each pipeline stage:
- `parse_document`, `detect_sections`, `extract_contact`, `normalize_skills`, `calculate_experience`, `validate_fields`

---

### Component 12: Pipeline Orchestrator

#### [NEW] [ingestion_pipeline.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/src/resume_ingestion/services/ingestion_pipeline.py)

The main orchestrator that chains all stages:

```
validate_file()
    → parse_document()           # Parser orchestration + OCR fallback
    → analyze_layout()           # Layout region detection
    → detect_sections()          # Section header detection
    → extract_information()      # Per-section extraction
    → normalize_data()           # Date, skill, education normalization
    → calculate_experience()     # Deterministic career math
    → validate_fields()          # Field validation
    → score_confidence()         # Confidence computation
    → assemble_profile()         # Build CandidateProfile
    → generate_quality_report()  # Quality metrics
```

**Graceful degradation**: Every stage wrapped in try/except. If ANY stage fails:
- Log the error with full context
- Continue with partial data
- Set extraction_confidence to 0.0 for failed sections
- Return a valid (possibly sparse) `CandidateProfile`
- Never return HTTP 500 for parsing failures

---

### Component 13: Docker & CI

#### [NEW] [Dockerfile](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/Dockerfile)

Multi-stage build:
1. **Builder stage**: Install Python deps, Tesseract, poppler-utils
2. **Runtime stage**: Copy only needed artifacts, non-root user, health check

#### [NEW] [docker-compose.yml](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/docker-compose.yml)

Local dev stack:
- `resume-ingestion` service (port 8000)
- `prometheus` (port 9090) with scrape config
- `jaeger` (port 16686) for trace visualization

---

### Component 14: Reference Data Files

#### [NEW] [data/skill_aliases.json](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/data/skill_aliases.json)

~500+ skill alias entries covering programming languages, frameworks, databases, cloud platforms, tools, and methodologies.

#### [NEW] [data/degree_aliases.json](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/data/degree_aliases.json)

~80+ degree abbreviation/alias entries.

#### [NEW] [data/section_headers.json](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/data/section_headers.json)

~15 section categories with ~120+ header pattern variations.

#### [NEW] [data/company_aliases.json](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/resume-ingestion-agent/data/company_aliases.json)

~50+ common company name normalizations.

---

### Component 15: Test Suite

#### Unit Tests (~9 files)

| Test File | Coverage |
|-----------|----------|
| `test_file_validator.py` | MIME detection, size limits, corruption, duplicates |
| `test_date_normalizer.py` | All date format conversions |
| `test_skill_normalizer.py` | Alias resolution, deduplication |
| `test_education_normalizer.py` | Degree alias resolution |
| `test_contact_extractor.py` | Email, phone, URL extraction |
| `test_experience_calculator.py` | Duration, gaps, overlaps |
| `test_field_validators.py` | Email, phone, date validation |
| `test_section_detector.py` | Header pattern matching |
| `test_confidence_scorer.py` | Confidence computation |

#### Integration Tests (~3 files)

| Test File | Coverage |
|-----------|----------|
| `test_ingestion_pipeline.py` | End-to-end pipeline with real resumes |
| `test_parser_orchestrator.py` | Parser fallback chain |
| `test_api_endpoints.py` | HTTP endpoint behavior, error handling |

#### Evaluation Suite

- `test_evaluation.py` — Runs against 50+ test resumes with ground truth
- Measures skill extraction F1, experience calculation error, parser stability
- Generates evaluation report

> [!NOTE]
> Test resume fixtures will include programmatically generated synthetic resumes covering all required formats (single-column, two-column, scanned, LaTeX, Canva, academic, industry).

---

## User Review Required

> [!IMPORTANT]
> **LLM extraction scope**: The spec mentions "Use LLM extraction only for ambiguous information." This plan implements ONLY deterministic regex/pattern-based extraction for v1. LLM-based extraction (e.g., using an OpenAI/Gemini API for ambiguous fields) would require adding an LLM provider dependency. Should I:
> - **(A)** Keep v1 purely deterministic (no LLM dependency) — simpler, faster, no API costs
> - **(B)** Add an optional LLM extraction fallback with a configurable provider

> [!IMPORTANT]
> **Docling availability**: Docling requires certain system dependencies (poppler, tesseract). On Windows development, Docling may have limited functionality. The implementation will use Docling when available and gracefully fall back to pypdf + Tesseract when not. Is this acceptable?

> [!WARNING]
> **Test resume generation**: Real resumes cannot be included for privacy reasons. The test suite will use programmatically generated synthetic resumes. For the 50-resume evaluation suite, I will create a generator script that produces diverse synthetic resumes. Ground truth will be embedded in the generation metadata. Is this approach acceptable, or do you have actual test resumes to provide?

---

## Open Questions

1. **File storage**: Should parsed resumes and their CandidateProfiles be persisted (to disk/database), or is this service purely stateless (process and return)?
   - Plan assumes **stateless** — process and return. Persistence is downstream.

2. **Async processing**: For large resumes, should the API support async processing (return a job ID, poll for results), or is synchronous processing sufficient for v1?
   - Plan assumes **synchronous** for v1.

3. **Rate limiting**: Should the upload endpoint have rate limiting?
   - Plan assumes **no rate limiting** for v1 (handled by API gateway in production).

---

## Verification Plan

### Automated Tests

```bash
# Unit tests
pytest tests/unit/ -v --cov=src/resume_ingestion --cov-report=term-missing

# Integration tests
pytest tests/integration/ -v

# Evaluation suite
pytest tests/evaluation/ -v --tb=long

# Full suite
pytest --cov=src/resume_ingestion --cov-report=html
```

### Manual Verification

1. Start the service with `uvicorn resume_ingestion.main:app --reload`
2. Upload sample resumes via `/api/v1/resume/parse`
3. Verify CandidateProfile structure and field correctness
4. Check Prometheus metrics at `/metrics`
5. Verify structured logs in JSON format
6. Test error handling with corrupted/empty/oversized files

### Target Metrics

| Metric | Target |
|--------|--------|
| Skill extraction F1 | ≥ 90% |
| Experience calculation error | ≤ ±0.5 years |
| Parser stability | 100% (no crashes) |
| API error handling | 0 unhandled exceptions |

---

## Execution Order

The implementation will proceed in this order to maintain testability at each step:

1. **Phase 1**: Project scaffolding, config, models (Components 1-2)
2. **Phase 2**: Upload validation, API endpoints (Components 3)
3. **Phase 3**: Parsers + OCR (Components 4-5)
4. **Phase 4**: Extraction pipeline (Component 6)
5. **Phase 5**: Normalization + experience calculator (Components 7-8)
6. **Phase 6**: Confidence + validation (Components 9-10)
7. **Phase 7**: Pipeline orchestrator (Component 12)
8. **Phase 8**: Observability (Component 11)
9. **Phase 9**: Reference data files (Component 14)
10. **Phase 10**: Docker + CI (Component 13)
11. **Phase 11**: Test suite + evaluation (Component 15)
