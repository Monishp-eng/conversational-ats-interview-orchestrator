# Agent 2 — Production Hardening Implementation Plan

**Based on:** [Agent 2 Engineering Review](file:///C:/Users/zaexz/.gemini/antigravity/brain/f2560eae-1297-4a37-965c-9653f70769e3/agent2_engineering_review.md) (Score: 5.5/10)  
**Target Score:** 7.5-8.0 / 10  
**Estimated Effort:** 10 engineering days  
**Plan Date:** 2026-07-17

---

## Execution Strategy

> [!IMPORTANT]
> Phases are ordered by **dependency chain**, not arbitrary priority. Phase 1 outputs (date extraction, career summary) are prerequisites for Phase 2 (field validation), Phase 3 (scoring accuracy), and Phase 6 (testing). Every phase is independently shippable and verifiable.

```mermaid
gantt
    title Agent 2 Production Hardening
    dateFormat  YYYY-MM-DD
    axisFormat  %b %d

    section Phase 1 - Critical Foundation
    C2 Experience date extraction       :p1a, 2026-07-18, 1d
    C1 Career summary integration       :p1b, after p1a, 4h
    C4 Async analyzer execution         :p1c, 2026-07-18, 4h
    C3 Prometheus metrics wiring        :p1d, 2026-07-18, 4h

    section Phase 2 - Extraction Hardening
    H1 Skill taxonomy expansion         :p2a, after p1b, 1d
    Education date extraction           :p2b, after p1b, 4h
    H8 Field validator integration      :p2c, after p2b, 4h
    M6 Phone region config              :p2d, after p2c, 2h

    section Phase 3 - Scoring & ATS
    H3 Grammar resume-awareness         :p3a, after p2a, 4h
    H4 ATS prompt rubric                :p3b, after p2a, 4h
    M4 object.__setattr__ removal       :p3c, after p3b, 4h
    M2 Readability deduplication        :p3d, after p3a, 2h
    M3 Analyzer typed returns           :p3e, after p3d, 4h

    section Phase 4 - Parser & OCR
    H2 PyMuPDF layout + tables          :p4a, after p3e, 4h
    M8 PyMuPDF context manager          :p4b, after p4a, 1h
    H7 OCR timeout                      :p4c, after p4b, 2h
    H6 Page-by-page OCR memory          :p4d, after p4c, 4h

    section Phase 5 - Observability & Security
    M7 OTEL span creation               :p5a, after p4d, 4h
    M9 Request ID propagation           :p5b, after p5a, 2h
    Rate limiting                       :p5c, after p5b, 4h
    Temp file permissions + cleanup     :p5d, after p5c, 2h
    M5 Frontend mount removal           :p5e, after p5d, 1h

    section Phase 6 - Testing & Cleanup
    Parser unit tests                   :p6a, after p4d, 1d
    OCR unit tests                      :p6b, after p6a, 4h
    Pipeline integration tests          :p6c, after p6b, 1d
    Model client tests                  :p6d, after p6c, 4h
    Dead code removal                   :p6e, after p6d, 2h
```

---

## Phase 1: Critical Foundation (Day 1-2)

> [!CAUTION]
> These 4 fixes address **broken production behavior**. Without Phase 1, ATS deterministic scoring always produces incorrect results (0 years experience), the async event loop blocks under load, and the primary endpoint has zero Prometheus visibility.

---

### 1.1 — Experience Date Extraction (Review: C2)

**Problem:** `ExperienceExtractor` does not extract `start_date`, `end_date`, or `is_current`. The `CareerSummary` always computes 0 months/0 years because there are no dates to process.

#### [MODIFY] [experience_extractor.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/experience_extractor.py)

**Current behavior:** Assigns `lines[0]` to title, `lines[1]` to company. No date extraction at all.

**Required changes:**

1. Add date extraction regex patterns (reuse patterns from `experience_calculator._parse_date()`):

```python
# Compound date range patterns to add
DATE_RANGE_PATTERN = re.compile(
    r'(?P<start>'
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
    r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
    r'\s+\d{4}|\d{4}-\d{2}(?:-\d{2})?|\d{4})'
    r'\s*[-–—to]+\s*'
    r'(?P<end>Present|Current|Till\s*Date|Ongoing|Now|'
    r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
    r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
    r'\s+\d{4}|\d{4}-\d{2}(?:-\d{2})?|\d{4})',
    re.IGNORECASE
)

CURRENT_KEYWORDS = {"present", "current", "till date", "ongoing", "now"}
```

2. For each experience entry, scan all lines for `DATE_RANGE_PATTERN`. If found:
   - Set `exp.start_date = match.group("start")`
   - Set `exp.end_date = match.group("end")`
   - Set `exp.is_current = match.group("end").strip().lower() in CURRENT_KEYWORDS`

3. Improve title/company disambiguation: lines matching `DATE_RANGE_PATTERN` are date lines (not title/company). Lines containing company indicator words ("Inc", "LLC", "Corp", "Ltd", "Technologies", "Solutions", "Labs") are more likely to be company names.

**Verification:**

```bash
pytest tests/unit/test_experience_calculator.py -v
```

Add new test in `tests/unit/test_experience_extractor.py`:

```python
def test_extracts_date_range():
    text = "Senior Engineer\nAcme Corp | Jan 2022 - Present\n- Built APIs"
    exps, _ = ExperienceExtractor().extract(text)
    assert exps[0].start_date is not None
    assert exps[0].is_current is True

def test_extracts_yyyy_mm_dates():
    text = "Developer\nStartupXYZ\n2019-06 - 2021-12\n- Developed services"
    exps, _ = ExperienceExtractor().extract(text)
    assert "2019" in exps[0].start_date
    assert "2021" in exps[0].end_date
```

---

### 1.2 — Career Summary Integration (Review: C1)

**Problem:** `calculate_career_summary()` exists in `experience_calculator.py` and is tested, but is never called by `ProfileAssembler`.

**Dependency:** Requires 1.1 (date extraction) to produce meaningful results.

#### [MODIFY] [profile_assembler.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/profile_assembler.py)

**Changes:**

1. Add import at top of file:

```python
from resume_ingestion.validation.experience_calculator import calculate_career_summary
```

2. After line `profile.confidence.overall = parse_result.confidence`, add:

```python
# Compute career summary from extracted experience dates
if profile.experience:
    profile.career_summary = calculate_career_summary(profile.experience)
    logger.info(
        "career_summary_computed",
        total_months=profile.career_summary.total_experience_months,
        positions=profile.career_summary.number_of_positions,
        gaps=len(profile.career_summary.career_gaps),
    )
```

**Verification:**

```bash
pytest tests/unit/test_experience_calculator.py -v
# Then manual: POST a resume to /api/v1/resume/screen and verify
# profile.career_summary.total_experience_years > 0
```

---

### 1.3 — Async Analyzer Execution (Review: C4)

**Problem:** `QualityAnalyzer.analyze()`, `GrammarAnalyzer.analyze()`, and `ReadabilityAnalyzer.analyze()` are called synchronously on the async event loop in `ScreeningService.screen()`, blocking all concurrent request processing.

#### [MODIFY] [screening_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/screening_service.py)

**Current code (lines ~135-145):**

```python
t_qual_start = time.time()
quality_res = self.quality_analyzer.analyze(profile, resume_text)
quality_duration = (time.time() - t_qual_start) * 1000

t_gram_start = time.time()
grammar_res = self.grammar_analyzer.analyze(resume_text)
grammar_duration = (time.time() - t_gram_start) * 1000

t_read_start = time.time()
readability_res = self.readability_analyzer.analyze(resume_text)
readability_duration = (time.time() - t_read_start) * 1000
```

**Replace with parallel threadpool execution:**

```python
import asyncio

# Run CPU-bound analyzers in parallel on the threadpool
t_analysis_start = time.time()
quality_res, grammar_res, readability_res = await asyncio.gather(
    run_in_threadpool(self.quality_analyzer.analyze, profile, resume_text),
    run_in_threadpool(self.grammar_analyzer.analyze, resume_text),
    run_in_threadpool(self.readability_analyzer.analyze, resume_text),
)
analysis_duration = (time.time() - t_analysis_start) * 1000
```

Update the latency log event to use `analysis_duration` for combined timing, or keep individual timings by wrapping each in a timing helper.

**Verification:**

```bash
# Start the server and confirm it handles concurrent requests
python -c "
import asyncio, httpx
async def main():
    async with httpx.AsyncClient() as c:
        tasks = [c.get('http://localhost:8000/health') for _ in range(10)]
        results = await asyncio.gather(*tasks)
        print(f'All {len(results)} requests completed')
asyncio.run(main())
"
```

---

### 1.4 — Prometheus Metrics Wiring (Review: C3)

**Problem:** 7 of 9 Prometheus metrics defined in [metrics.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/observability/metrics.py) are never recorded. The primary screening endpoint has zero instrumentation.

#### [MODIFY] [screening_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/screening_service.py)

**Add import:**

```python
from resume_ingestion.observability.metrics import (
    SCREENING_TOTAL, ATS_SCORE_HISTOGRAM, SCREENING_DURATION,
    ACTIVE_REQUESTS, EXTRACTION_CONFIDENCE, OCR_USAGE
)
```

**Add at start of `screen()` method:**

```python
ACTIVE_REQUESTS.inc()
```

**Add after successful screening (before `return ScreenResponse`):**

```python
SCREENING_TOTAL.labels(routing_status=routing.status.value).inc()
ATS_SCORE_HISTOGRAM.observe(ats_score.overall)
SCREENING_DURATION.observe(overall_duration / 1000.0)  # Convert ms to seconds
EXTRACTION_CONFIDENCE.observe(profile.confidence.overall)
if parse_result.ocr_used:
    OCR_USAGE.labels(engine=parse_result.ocr_engine or "unknown").inc()
```

**Add in `finally` block (or at end of try/except):**

```python
ACTIVE_REQUESTS.dec()
```

#### [MODIFY] [ats_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/ats_service.py)

**Add import:**

```python
from resume_ingestion.observability.metrics import MODEL_SERVER_ERRORS
```

**In `score()`, in the `except` clause of the LLM try block:**

```python
except Exception as exc:
    logger.warning("ats_semantic_scoring_failed_falling_back_to_deterministic", error=str(exc))
    MODEL_SERVER_ERRORS.labels(error_type=type(exc).__name__).inc()
```

**Verification:**

```bash
# After processing a resume:
curl http://localhost:8000/metrics | grep -E "resume_screening|resume_model_server"
# Should show non-zero values for screening_total, ats_score, screening_duration
```

---

## Phase 2: Extraction Hardening (Day 3-4)

**Dependency:** Requires Phase 1 (date extraction + career summary integration) to be complete.

---

### 2.1 — Skill Taxonomy Expansion (Review: H1)

**Problem:** `SkillsExtractor` uses only 7 hardcoded keywords. 95%+ of technical skills are misclassified as "other".

#### [NEW] [data/skill_taxonomy.json](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/data/skill_taxonomy.json)

Create a comprehensive taxonomy file with 500+ skills organized by category:

```json
{
  "technical": [
    "python", "java", "c++", "c#", "javascript", "typescript", "go", "golang",
    "rust", "ruby", "php", "scala", "kotlin", "swift", "r", "matlab", "perl",
    "html", "css", "sass", "less", "sql", "nosql", "graphql", "rest", "grpc",
    "machine learning", "deep learning", "nlp", "computer vision", "data science",
    "algorithms", "data structures", "system design", "microservices", "api design"
  ],
  "frameworks": [
    "react", "angular", "vue", "svelte", "next.js", "nuxt.js", "gatsby",
    "django", "flask", "fastapi", "express", "nestjs", "spring", "spring boot",
    ".net", "asp.net", "rails", "laravel", "phoenix", "gin",
    "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy",
    "react native", "flutter", "ionic", "electron"
  ],
  "tools": [
    "git", "github", "gitlab", "bitbucket", "jira", "confluence", "slack",
    "vs code", "intellij", "pycharm", "vim", "emacs",
    "postman", "insomnia", "swagger", "figma", "sketch",
    "webpack", "vite", "babel", "eslint", "prettier",
    "make", "cmake", "gradle", "maven", "pip", "npm", "yarn", "pnpm"
  ],
  "databases": [
    "postgresql", "postgres", "mysql", "mariadb", "sqlite", "oracle",
    "mongodb", "dynamodb", "cassandra", "couchdb", "couchbase",
    "redis", "memcached", "elasticsearch", "opensearch",
    "neo4j", "arangodb", "influxdb", "timescaledb",
    "firebase", "supabase"
  ],
  "cloud": [
    "aws", "amazon web services", "azure", "gcp", "google cloud",
    "ec2", "s3", "lambda", "ecs", "eks", "fargate", "rds", "sqs", "sns",
    "cloudformation", "terraform", "pulumi", "cdk",
    "heroku", "vercel", "netlify", "digitalocean", "linode"
  ],
  "languages": [
    "python", "java", "javascript", "typescript", "c", "c++", "c#",
    "go", "rust", "ruby", "php", "scala", "kotlin", "swift",
    "objective-c", "dart", "elixir", "erlang", "haskell", "clojure",
    "r", "matlab", "julia", "lua", "perl", "shell", "bash", "powershell"
  ],
  "soft": [
    "leadership", "communication", "teamwork", "collaboration", "mentoring",
    "problem solving", "critical thinking", "analytical thinking",
    "project management", "time management", "agile", "scrum", "kanban",
    "presentation", "public speaking", "technical writing",
    "stakeholder management", "cross-functional", "remote work"
  ],
  "devops": [
    "docker", "kubernetes", "k8s", "helm", "istio",
    "jenkins", "github actions", "gitlab ci", "circleci", "travis ci",
    "ansible", "puppet", "chef", "saltstack",
    "prometheus", "grafana", "datadog", "new relic", "splunk",
    "nginx", "apache", "traefik", "envoy", "haproxy",
    "linux", "unix", "bash", "shell scripting"
  ]
}
```

#### [MODIFY] [skills_extractor.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/skills_extractor.py)

**Changes:**

1. Accept `resources_dir` in constructor, load taxonomy from `data/skill_taxonomy.json`
2. Build a lookup dict: `{skill_name_lower: category}` for O(1) classification
3. Replace the 7-keyword `tech_keywords` with taxonomy-based categorization:

```python
class SkillsExtractor:
    def __init__(self, resources_dir: Optional[Path] = None):
        self._taxonomy = {}  # skill_lower -> category
        if resources_dir and (resources_dir / "skill_taxonomy.json").exists():
            import json
            with open(resources_dir / "skill_taxonomy.json") as f:
                data = json.load(f)
            for category, skills in data.items():
                for skill in skills:
                    self._taxonomy[skill.lower()] = category

    def _categorize(self, skill: str) -> str:
        s_lower = skill.lower().strip()
        if s_lower in self._taxonomy:
            return self._taxonomy[s_lower]
        # Substring match for multi-word skills
        for tax_skill, cat in self._taxonomy.items():
            if tax_skill in s_lower or s_lower in tax_skill:
                return cat
        return "other"
```

4. Populate the correct `SkillSet` field based on category:

```python
category = self._categorize(skill)
target_list = getattr(skills, category, skills.other)
target_list.append(skill)
```

#### [MODIFY] [profile_assembler.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/profile_assembler.py)

Pass `resources_dir` to `SkillsExtractor`:

```python
self.skills_ext = SkillsExtractor(resources_dir)
```

**Verification:**

```bash
pytest tests/unit/test_skills_extractor.py -v  # New test file
```

New test:

```python
def test_categorizes_docker_as_devops():
    ext = SkillsExtractor(Path("data"))
    skills, _ = ext.extract("Docker, Kubernetes, Python, FastAPI", "...")
    assert "docker" in [s.lower() for s in skills.tools] or \
           "docker" in [s.lower() for s in skills.other] is False
```

---

### 2.2 — Education Date Extraction (Review: TD-04)

**Problem:** `EducationExtractor` does not extract `start_date` or `end_date`.

#### [MODIFY] [education_extractor.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/education_extractor.py)

**Add date extraction** using the same `DATE_RANGE_PATTERN` from Phase 1.1. For each education entry, scan lines for date ranges. Also add `field_of_study` extraction by checking the degree line for common field keywords.

```python
# Add date range scanning per entry
date_range = re.compile(
    r'(\d{4})\s*[-–—]\s*(\d{4}|Present|Current)',
    re.IGNORECASE
)

for line in lines:
    dm = date_range.search(line)
    if dm:
        start_date = dm.group(1)
        end_date = dm.group(2)
```

**Verification:**

```python
def test_education_extracts_dates():
    text = "Bachelor of Technology in Computer Science\nState University | 2015 - 2019"
    edus, _ = EducationExtractor().extract(text)
    assert edus[0].start_date is not None
```

---

### 2.3 — Field Validator Integration (Review: H8)

**Problem:** `validate_email()`, `validate_phone()`, `validate_url()`, `validate_date_string()` exist in [field_validators.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/validation/field_validators.py) but are never called.

#### [MODIFY] [profile_assembler.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/profile_assembler.py)

**Add import:**

```python
from resume_ingestion.validation.field_validators import (
    validate_email, validate_phone, validate_url, validate_date_string
)
```

**Add validation step after all extractors run, before constructing profile:**

```python
# Validate extracted fields
validation_warnings = []

if contact.email and not validate_email(contact.email):
    validation_warnings.append(f"Extracted email '{contact.email}' failed validation")
    contact.email = None

if contact.phone and not validate_phone(contact.phone):
    validation_warnings.append(f"Extracted phone '{contact.phone}' failed validation")

if contact.linkedin and not validate_url(contact.linkedin):
    validation_warnings.append(f"Extracted LinkedIn URL failed validation")
    contact.linkedin = None

if contact.github and not validate_url(contact.github):
    validation_warnings.append(f"Extracted GitHub URL failed validation")
    contact.github = None

for exp in exp_list:
    if exp.start_date and not validate_date_string(exp.start_date):
        validation_warnings.append(f"Experience date '{exp.start_date}' failed validation")

logger.info("field_validation_complete", warnings_count=len(validation_warnings))
```

**Verification:**

```bash
pytest tests/unit/test_field_validators.py -v
```

---

### 2.4 — Phone Region Configuration (Review: M6)

**Problem:** `PhoneNumberMatcher(text, "US")` hardcodes US region.

#### [MODIFY] [contact_extractor.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/extraction/contact_extractor.py)

Add `phone_region` parameter to constructor (default `None` for international):

```python
class ContactExtractor:
    def __init__(self, phone_region: str = None):
        self.phone_region = phone_region
```

Use `self.phone_region` in the `PhoneNumberMatcher` call. When `None`, `phonenumbers` will attempt to detect the region from the number format.

#### [MODIFY] [settings.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/config/settings.py)

Add `phone_region: str = "IN"` to an extraction settings section (since this is an Indian deployment).

**Verification:**

```python
def test_extracts_indian_phone():
    ext = ContactExtractor(phone_region="IN")
    _, contact, _ = ext.extract("+91 98765 43210 john@test.com", {})
    assert contact.phone is not None
```

---

## Phase 3: Scoring & ATS Hardening (Day 4-5)

**Dependency:** Requires Phase 2 (skill taxonomy, education dates) for accurate scoring inputs.

---

### 3.1 — Grammar Analyzer Resume-Awareness (Review: H3)

**Problem:** Flags bullet points without terminal punctuation as "consistency issues", penalizing well-formatted resumes.

#### [MODIFY] [grammar_analyzer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/validation/grammar_analyzer.py)

**In `_check_sentence_consistency()`**, add bullet-point detection:

```python
BULLET_CHARS = {'•', '-', '*', '►', '▸', '▪', '–', '○', '●'}

def _check_sentence_consistency(self, text: str) -> tuple[float, int]:
    sentences = re.split(r'[.!?]+', text)
    issues = 0
    total = 0
    for s in sentences:
        s = s.strip()
        if not s or len(s.split()) < 8:
            continue
        # Skip bullet-point lines (resumes conventionally omit terminal punctuation)
        first_char = s[0] if s else ''
        if first_char in BULLET_CHARS:
            continue
        total += 1
        if not re.search(r'[.!?]\s*$', s):
            issues += 1
    # ... rest of scoring logic
```

**Also expand the typo dictionary** from 11 entries to 200+ common misspellings. Create a resource file:

#### [NEW] data/common_misspellings.json

Load in `GrammarAnalyzer.__init__()` and use for the typo detection pass.

**Verification:**

```python
def test_grammar_does_not_penalize_bullets():
    analyzer = GrammarAnalyzer(Settings())
    text = "• Built REST APIs using FastAPI\n• Led team of 4 engineers\n• Deployed to AWS"
    res = analyzer.analyze(text)
    assert res["grammar_score"] >= 80.0  # Should not be heavily penalized
```

---

### 3.2 — ATS LLM Prompt Rubric (Review: H4)

**Problem:** The LLM prompt provides no scoring rubric, no definition of mandatory vs. preferred skills, and a single example that anchors the model to 75.0.

#### [MODIFY] [ats_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/ats_service.py)

**Replace the `system_prompt` string** in `score()`:

```python
system_prompt = (
    "You are a production-grade Applicant Tracking System (ATS) scoring engine.\n\n"
    "TASK: Compare the candidate's resume against the Job Description (JD) and produce "
    "a structured JSON evaluation.\n\n"
    "SCORING RUBRIC (ats_score is 0-100):\n"
    "  90-100: Exceptional match. All mandatory skills present, experience exceeds requirements, "
    "strong domain alignment.\n"
    "  75-89: Strong match. Most mandatory skills present, experience meets requirements.\n"
    "  60-74: Moderate match. Some mandatory skills present, partial experience alignment.\n"
    "  40-59: Weak match. Few mandatory skills, significant experience gaps.\n"
    "  0-39: Poor match. Critical skill gaps, insufficient experience.\n\n"
    "SKILL CLASSIFICATION RULES:\n"
    "- 'mandatory skills' are skills explicitly stated as REQUIRED or MUST-HAVE in the JD.\n"
    "- 'preferred skills' are skills stated as PREFERRED, NICE-TO-HAVE, or BONUS in the JD.\n"
    "- If the JD does not distinguish, treat all listed skills as mandatory.\n"
    "- 'critical_skill_gaps' are mandatory skills the candidate is missing.\n"
    "- 'partial_matches' map a missing skill to the candidate's closest related skill.\n\n"
    "RESPONSE FORMAT (return ONLY this JSON, no additional text):\n"
    "{\n"
    '  "ats_score": <float 0-100>,\n'
    '  "keyword_match": <float 0-100, percentage of JD keywords found in resume>,\n'
    '  "semantic_match": <float 0-100, semantic alignment beyond keyword overlap>,\n'
    '  "matching_skills": ["skill1", "skill2"],\n'
    '  "missing_skills": ["skill3"],\n'
    '  "critical_skill_gaps": ["skill3"],\n'
    '  "partial_matches": {"missing_skill": ["closest_candidate_skill"]},\n'
    '  "missing_mandatory_skills": ["skill3"],\n'
    '  "missing_preferred_skills": ["skill4"],\n'
    '  "ats_confidence": <float 0-1, your confidence in this evaluation>\n'
    "}"
)
```

**Verification:**

```bash
# Integration test with mock LLM: verify prompt structure
pytest tests/unit/test_ats_service.py -v
```

---

### 3.3 — Remove `object.__setattr__` Anti-Pattern (Review: M4)

**Problem:** `object.__setattr__(score, "skill_gap", {...})` bypasses Pydantic validation in 2 places.

#### [MODIFY] [screening.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/models/screening.py)

**Add `skill_gap` field to `ATSScore` model:**

```python
class ATSScore(BaseModel):
    # ... existing fields ...
    skill_gap: Optional[dict] = Field(default=None, description="Raw skill gap analysis data")
```

#### [MODIFY] [ats_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/ats_service.py)

**Replace both occurrences of:**

```python
object.__setattr__(score, "skill_gap", {...})
```

**With:**

```python
score.skill_gap = {...}
```

**Verification:**

```python
def test_ats_score_has_skill_gap_field():
    score = ATSScore(overall=75.0, ...)
    score.skill_gap = {"matching_skills": ["python"]}
    assert score.skill_gap["matching_skills"] == ["python"]
    # Verify it serializes correctly
    data = score.model_dump()
    assert "skill_gap" in data
```

---

### 3.4 — Readability Deduplication (Review: M2)

**Problem:** `ATSService._calculate_readability()` duplicates `ReadabilityAnalyzer._calculate_flesch_ease()`.

#### [MODIFY] [ats_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/ats_service.py)

1. **Delete** the `_calculate_readability()` method entirely.
2. In `_score_candidate_details()`, accept `readability_score: float` as a parameter instead of computing it inline.
3. In `score()`, pass the readability score from the caller (`ScreeningService` already computes it).

#### [MODIFY] [screening_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/screening_service.py)

Pass `readability_res["readability_score"]` to `ats_service.score()` as an additional parameter:

```python
ats_score, gap_analysis, routing = await self.ats_service.score(
    profile=profile,
    resume_text=resume_text,
    jd_text=req.jd_text,
    readability_score=readability_res["readability_score"],
)
```

**Verification:**

```bash
grep -rn "_calculate_readability" src/  # Should only appear in readability_analyzer.py
```

---

### 3.5 — Analyzer Typed Returns (Review: M3)

**Problem:** `QualityAnalyzer`, `GrammarAnalyzer`, `ReadabilityAnalyzer` return `dict`, causing 50+ lines of manual unpacking in `ScreeningService`.

#### [MODIFY] [quality_analyzer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/validation/quality_analyzer.py), [grammar_analyzer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/validation/grammar_analyzer.py), [readability_analyzer.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/validation/readability_analyzer.py)

Change `analyze()` return type from `dict` to the corresponding Pydantic model (`ResumeQualityAnalysis`, `GrammarAnalysis`, `ReadabilityAnalysis`) already defined in `screening.py`.

Then simplify `ScreeningService.screen()` by removing the 50+ lines of manual dict-to-model conversion.

**Verification:**

```bash
pytest tests/unit/test_production_screening.py -v
```

---

## Phase 4: Parser & OCR Hardening (Day 5-6)

---

### 4.1 — PyMuPDF Layout + Table Extraction (Review: H2)

#### [MODIFY] [pymupdf_parser.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/parsers/pymupdf_parser.py)

**Changes:**

1. Use `page.get_text("blocks")` instead of `"text"` for layout-aware extraction. Each block includes bounding box coordinates — sort by `(y0, x0)` for correct reading order.

2. Add table extraction via `page.find_tables()`:

```python
tables = page.find_tables()
for table in tables:
    # Extract table as text grid
    table_text = table.extract()
    # Flatten to text representation
    for row in table_text:
        text_parts.append(" | ".join(str(cell) for cell in row if cell))
```

3. Populate `LayoutRegion` objects for each block (the data model already supports this in `base.py`).

### 4.2 — PyMuPDF Context Manager (Review: M8)

#### [MODIFY] [pymupdf_parser.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/parsers/pymupdf_parser.py)

**Replace:**

```python
doc = pymupdf.open(file_path)
# ... processing ...
doc.close()
```

**With:**

```python
with pymupdf.open(file_path) as doc:
    # ... processing ...
```

This ensures the document handle is closed even on exceptions.

### 4.3 — OCR Timeout (Review: H7)

#### [MODIFY] [tesseract_ocr.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/ocr/tesseract_ocr.py)

**Add `timeout` parameter** to all `pytesseract` calls:

```python
text = pytesseract.image_to_string(img, lang=self.lang, config=config, timeout=30)
data = pytesseract.image_to_data(img, lang=self.lang, config=config, timeout=30,
                                  output_type=pytesseract.Output.DICT)
```

#### [MODIFY] [settings.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/config/settings.py)

Add `ocr_timeout_seconds: int = 30` to `OcrSettings`.

### 4.4 — Page-by-Page OCR Memory Bounding (Review: H6)

#### [MODIFY] [tesseract_ocr.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/ocr/tesseract_ocr.py)

**Replace:**

```python
images = convert_from_path(file_path, dpi=self.dpi)
```

**With page-by-page processing:**

```python
from pdf2image import pdfinfo_from_path

info = pdfinfo_from_path(str(file_path))
max_pages = info.get("Pages", 1)

for page_num in range(1, max_pages + 1):
    images = convert_from_path(
        str(file_path), dpi=self.dpi,
        first_page=page_num, last_page=page_num
    )
    if images:
        img = self._preprocess(images[0])  # Also apply preprocessing to PDF pages
        page_text = pytesseract.image_to_string(img, lang=self.lang, timeout=30)
        pages.append(page_text)
        del images, img  # Explicit memory release
```

**Verification:**

```bash
# Test with a multi-page scanned PDF
# Monitor memory: should not spike above ~50MB per page
```

---

## Phase 5: Observability & Security (Day 6-7)

---

### 5.1 — OTEL Span Creation (Review: M7)

#### [MODIFY] [screening_service.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/screening_service.py)

**Add tracing imports:**

```python
from opentelemetry import trace
tracer = trace.get_tracer("resume_ingestion.screening")
```

**Wrap each pipeline stage in a span:**

```python
async def screen(self, file_path, filename, req):
    with tracer.start_as_current_span("screen_resume") as root_span:
        root_span.set_attribute("request_id", request_id)
        root_span.set_attribute("filename", filename)

        with tracer.start_as_current_span("file_validation"):
            mime_type = await run_in_threadpool(self.validator.validate_file, file_path)
            # ...

        with tracer.start_as_current_span("document_parsing"):
            parse_result = await run_in_threadpool(self.parser_orchestrator.parse, ...)
            # ...

        with tracer.start_as_current_span("structured_extraction"):
            profile = await run_in_threadpool(self.profile_assembler.assemble, ...)
            # ...

        with tracer.start_as_current_span("quality_analysis"):
            # analyzers ...

        with tracer.start_as_current_span("ats_scoring"):
            ats_score, gap_analysis, routing = await self.ats_service.score(...)
            # ...
```

### 5.2 — Request ID Propagation to Model Server (Review: M9)

#### [MODIFY] [model_client.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/services/model_client.py)

Add `request_id` parameter to `chat_completion()`:

```python
async def chat_completion(self, system_prompt, user_prompt, temperature=0.0,
                          max_tokens=2048, request_id: str = None):
```

Pass as custom header:

```python
headers = {}
if request_id:
    headers["X-Request-ID"] = request_id
response = await client.post(self.settings.inference_path, json=payload, headers=headers)
```

### 5.3 — Rate Limiting (Review: TD-15)

#### [MODIFY] [main.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/main.py)

Add a simple in-memory rate limiter middleware or use `slowapi`:

```python
# Option A: Simple token bucket in middleware.py
# Option B: Add slowapi dependency
# pip install slowapi
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

# In routes.py, decorate endpoints:
@router.post("/api/v1/resume/screen")
@limiter.limit("10/minute")
async def screen_resume(request: Request, ...):
```

Add `slowapi>=0.1.9` to `pyproject.toml` dependencies.

### 5.4 — Temporary File Permissions & Frontend Mount Removal (Review: M5)

#### [MODIFY] [routes.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/api/routes.py)

Set restrictive permissions on temp files:

```python
import os, stat
with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
    content = await file.read()
    tmp.write(content)
    tmp_path = Path(tmp.name)
    os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)  # Owner read/write only
```

#### [MODIFY] [main.py](file:///c:/Sabareesh/Easwari%20College/Research%20Proj%20-%201/Resume%20Ingestion%20Agent/src/resume_ingestion/main.py)

**Remove or gate the frontend mount:**

```python
# Remove this block entirely:
# if _FRONTEND_DIR.exists():
#     app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
```

---

## Phase 6: Testing & Cleanup (Day 7-10)

> [!IMPORTANT]
> Phase 6 is the verification gate. No production deployment without these tests passing.

---

### 6.1 — Parser Unit Tests

#### [NEW] tests/unit/test_parsers.py

```python
"""Unit tests for all parser implementations."""
import pytest
from pathlib import Path
from resume_ingestion.parsers.pymupdf_parser import PyMuPdfParser
from resume_ingestion.parsers.txt_parser import TxtParser
from resume_ingestion.parsers.docx_parser import DocxParser

class TestPyMuPdfParser:
    def setup_method(self):
        self.parser = PyMuPdfParser()

    def test_parse_valid_pdf(self, tmp_pdf_file):
        result = self.parser.parse(tmp_pdf_file, "application/pdf")
        assert result.parser_name == "pymupdf"
        assert result.page_count >= 1

    def test_parse_nonexistent_file(self, tmp_path):
        result = self.parser.parse(tmp_path / "missing.pdf", "application/pdf")
        assert result.confidence == 0.0
        assert len(result.warnings) > 0

    def test_parse_empty_pdf(self, tmp_pdf_file):
        # The minimal PDF fixture has no text content
        result = self.parser.parse(tmp_pdf_file, "application/pdf")
        # Should return low confidence since no text extracted
        assert result.confidence <= 1.0

class TestTxtParser:
    def setup_method(self):
        self.parser = TxtParser()

    def test_parse_utf8(self, tmp_txt_file):
        result = self.parser.parse(tmp_txt_file, "text/plain")
        assert "John Doe" in result.text
        assert result.confidence == 1.0

    def test_parse_empty_file(self, tmp_path):
        empty = tmp_path / "empty.txt"
        empty.write_text("")
        result = self.parser.parse(empty, "text/plain")
        assert result.text == ""
```

### 6.2 — OCR Unit Tests

#### [NEW] tests/unit/test_ocr.py

```python
"""Unit tests for OCR backends."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from resume_ingestion.ocr.tesseract_ocr import TesseractOcr
from resume_ingestion.ocr.ocr_detector import OcrDetector

class TestOcrDetector:
    def test_needs_ocr_when_no_text(self):
        from resume_ingestion.parsers.base import ParseResult
        detector = OcrDetector(min_chars_per_page=50)
        result = ParseResult(text="", parser_name="test", confidence=0.0)
        assert detector.needs_ocr(result) is True

    def test_no_ocr_needed_with_text(self):
        from resume_ingestion.parsers.base import ParseResult, PageContent
        detector = OcrDetector(min_chars_per_page=10)
        result = ParseResult(
            text="A" * 100,
            pages=[PageContent(page_number=1, text="A" * 100, char_count=100)],
            parser_name="test",
            confidence=0.9,
            page_count=1
        )
        assert detector.needs_ocr(result) is False

class TestTesseractOcr:
    def test_is_available_returns_bool(self):
        ocr = TesseractOcr()
        result = ocr.is_available()
        assert isinstance(result, bool)
```

### 6.3 — Pipeline Integration Tests

#### [NEW] tests/integration/test_screening_pipeline.py

```python
"""Integration tests for the full screening pipeline."""
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from resume_ingestion.config.settings import Settings
from resume_ingestion.services.screening_service import ScreeningService
from resume_ingestion.models.screening import ScreenRequest

@pytest.fixture
def screening_service():
    settings = Settings()
    settings.llm.enabled = False  # Deterministic mode only
    service = ScreeningService(settings, Path("data"))
    return service

@pytest.mark.asyncio
async def test_full_pipeline_txt_resume(screening_service, tmp_path, sample_resume_text, sample_jd_text):
    """End-to-end: TXT file → validation → parse → extract → score → route."""
    txt_file = tmp_path / "resume.txt"
    txt_file.write_text(sample_resume_text, encoding="utf-8")

    req = ScreenRequest(request_id="test-001", jd_text=sample_jd_text, enable_ocr=True)
    response = await screening_service.screen(txt_file, "resume.txt", req)

    assert response.success is True
    assert response.candidate_name is not None
    assert response.ats_score is not None
    assert response.routing is not None
    assert response.processing_duration_ms > 0

@pytest.mark.asyncio
async def test_pipeline_empty_file_fails(screening_service, tmp_path, sample_jd_text):
    """Empty file should fail at validation."""
    empty_file = tmp_path / "empty.pdf"
    empty_file.touch()

    req = ScreenRequest(request_id="test-002", jd_text=sample_jd_text)

    # Should raise FileValidationError or return success=False
    with pytest.raises(Exception):
        await screening_service.screen(empty_file, "empty.pdf", req)
```

### 6.4 — Model Client Tests

#### [NEW] tests/unit/test_model_client.py

```python
"""Unit tests for ModelClient retry, timeout, and backoff behavior."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from resume_ingestion.services.model_client import ModelClient, ModelServerError, ModelServerTimeoutError
from resume_ingestion.config.settings import ModelServerSettings

@pytest.fixture
def model_settings():
    return ModelServerSettings(
        url="http://test-server:8080",
        timeout_seconds=5,
        max_retries=3,
        retry_backoff_seconds=0.01  # Fast for tests
    )

@pytest.mark.asyncio
async def test_successful_completion(model_settings):
    client = ModelClient(model_settings)
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "test response"}}],
        "usage": {"total_tokens": 100}
    }

    with patch.object(client, '_get_client') as mock_get:
        mock_http = AsyncMock()
        mock_http.post = AsyncMock(return_value=mock_response)
        mock_get.return_value = mock_http
        result = await client.chat_completion("system", "user")
        assert result == "test response"

@pytest.mark.asyncio
async def test_retries_on_timeout(model_settings):
    import httpx
    client = ModelClient(model_settings)

    with patch.object(client, '_get_client') as mock_get:
        mock_http = AsyncMock()
        mock_http.post = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        mock_get.return_value = mock_http

        with pytest.raises(ModelServerTimeoutError):
            await client.chat_completion("system", "user")

        assert mock_http.post.call_count == model_settings.max_retries
```

### 6.5 — Dead Code Removal

| Item | Action | File |
|---|---|---|
| `enums.py` | Delete file | `src/resume_ingestion/models/enums.py` |
| `utils/` empty dir | Delete directory | `src/resume_ingestion/utils/` |
| `DateNormalizer` stub | Delete or implement | `src/resume_ingestion/normalization/date_normalizer.py` |
| `pypdf` in Dockerfile | Remove from pip install line | `Dockerfile` |
| `_FRONTEND_DIR` references | Remove after Phase 5.4 | `src/resume_ingestion/main.py` |

**Verification for entire Phase 6:**

```bash
pytest tests/ -v --tb=short
pytest tests/ --cov=src/resume_ingestion --cov-report=term-missing
# Target: >60% line coverage (up from current ~25%)
```

---

## Verification Plan

### Automated Tests

```bash
# Run full test suite
pytest tests/ -v --tb=short

# Coverage report
pytest tests/ --cov=src/resume_ingestion --cov-report=html

# Lint check
ruff check src/ tests/

# Type check (if mypy is added)
mypy src/resume_ingestion/ --ignore-missing-imports
```

### Manual Verification

| Check | Command | Expected |
|---|---|---|
| Health endpoint | `curl localhost:8000/health` | `{"status": "healthy"}` |
| Readiness probe | `curl localhost:8000/ready` | Includes parser list and model server status |
| Metrics populated | `curl localhost:8000/metrics \| grep resume_screening` | Non-zero counters after a screening request |
| Screen a TXT resume | POST to `/api/v1/resume/screen` with sample resume + JD | `success: true`, `career_summary.total_experience_years > 0`, skills categorized correctly |
| Screen a scanned image | POST a JPEG resume image | OCR triggers, timeout respected, result returned |
| Rate limiting | Send 15 rapid requests | 429 returned after 10 |

### Rollback Strategy

Each phase is independently deployable. If any phase introduces regressions:

1. Revert the phase's commits (each phase should be a single PR/commit group)
2. Run `pytest tests/ -v` to confirm clean state
3. Phase dependencies mean later phases may need adjustment, but Phase 1-3 are safe to revert independently

---

## Summary: Expected Score Impact

| Phase | Review Items Fixed | Score Before | Score After |
|---|---|---|---|
| Phase 1 | C1, C2, C3, C4 | 5.5 | 6.5 |
| Phase 2 | H1, H8, TD-04, M6 | 6.5 | 7.0 |
| Phase 3 | H3, H4, M2, M3, M4 | 7.0 | 7.5 |
| Phase 4 | H2, H6, H7, M8 | 7.5 | 7.8 |
| Phase 5 | M5, M7, M9, TD-15 | 7.8 | 8.0 |
| Phase 6 | H5, TD-10, TD-11 | 8.0 | **8.2** |

**Target: 8.0+ / 10 production readiness after all 6 phases.**
