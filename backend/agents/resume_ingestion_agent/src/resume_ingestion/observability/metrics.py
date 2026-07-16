from prometheus_client import Counter, Histogram, Gauge

# ── Ingestion Metrics ────────────────────────────────────────────────────────

UPLOAD_COUNT = Counter(
    "resume_ingest_uploads_total",
    "Total number of resume uploads",
    ["status", "mime_type"]
)

PARSE_DURATION = Histogram(
    "resume_ingest_parse_duration_seconds",
    "Time spent parsing documents",
    ["parser"]
)

OCR_USAGE = Counter(
    "resume_ingest_ocr_total",
    "Total number of OCR fallbacks triggered",
    ["engine"]
)

EXTRACTION_CONFIDENCE = Histogram(
    "resume_ingest_extraction_confidence",
    "Overall confidence score of extractions"
)

ACTIVE_REQUESTS = Gauge(
    "resume_ingest_active_requests",
    "Number of requests currently being processed"
)

# ── ATS Screening Metrics ────────────────────────────────────────────────────

SCREENING_TOTAL = Counter(
    "resume_screening_total",
    "Total number of screening requests",
    ["routing_status"]  # accepted | rejected | review
)

ATS_SCORE_HISTOGRAM = Histogram(
    "resume_screening_ats_score",
    "Distribution of ATS scores (0-100)",
    buckets=[10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
)

SCREENING_DURATION = Histogram(
    "resume_screening_duration_seconds",
    "End-to-end time for the screening endpoint"
)

MODEL_SERVER_ERRORS = Counter(
    "resume_model_server_errors_total",
    "Total number of remote model server errors",
    ["error_type"]  # timeout | http_error | parse_error
)
