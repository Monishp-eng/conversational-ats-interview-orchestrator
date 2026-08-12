import sys
import os
import uuid
import json
import logging
import httpx
import jwt
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, APIRouter, Depends, UploadFile, File, Form, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.shared.config import settings
from backend.shared.database.connection import SessionLocal, engine, get_db
from backend.shared.models.db_models import Base, Candidate, Resume, CandidateProfile, InterviewSession, EmailLog, EvaluationResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resume_screening_agent")

app = FastAPI(
    title="Resume Screening & ATS Orchestrator Agent",
    description="Human-in-the-loop screening, parsing, ATS scoring, and recruiter decision service."
)

router = APIRouter()

# Each service can be started independently during local development.  Ensure
# the shared schema exists before an upload or recruiter decision is handled.
Base.metadata.create_all(bind=engine)

allowed_origins = [
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://localhost:5173",
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Request / Response Schemas ---

class CandidateItem(BaseModel):
    candidate_id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    ats_score: Optional[float] = None
    status: str
    resume_summary: Optional[str] = None
    skills: List[str] = []
    projects: List[Dict[str, Any]] = []
    experience: List[Dict[str, Any]] = []
    education: List[Dict[str, Any]] = []
    interview_session_id: Optional[str] = None
    interview_link: Optional[str] = None
    email_status: Optional[str] = None
    overall_score: Optional[float] = None
    hiring_recommendation: Optional[str] = None
    ats_breakdown: Dict[str, Any] = {}

class CandidatesListResponse(BaseModel):
    candidates: List[CandidateItem]

class DecisionRequest(BaseModel):
    candidate_id: str
    action: str  # "Accept" or "Reject"
    reason: Optional[str] = None
    recruiter_email: Optional[str] = None

class DecisionResponse(BaseModel):
    status: str
    candidate_id: str
    action: str
    session_id: Optional[str] = None
    interview_url: Optional[str] = None

class ScreenResultResponse(BaseModel):
    candidate_id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    ats_score: float
    resume_summary: str
    strengths: List[str]
    weaknesses: List[str]
    missing_skills: List[str]
    jd_match_percent: float
    skills: List[str]
    projects: List[Dict[str, Any]]
    experience: List[Dict[str, Any]]
    education: List[Dict[str, Any]]
    keyword_coverage: float
    skill_coverage: float
    potential_improvements: List[str]
    status: str
    ats_breakdown: Dict[str, Any]

def extract_text_from_pdf(file_path: Path) -> str:
    """Robust PDF text extraction using fitz (PyMuPDF) or pypdf."""
    text = ""
    try:
        import fitz
        doc = fitz.open(file_path)
        for page in doc:
            text += page.get_text()
        if text.strip():
            logger.info("PDF parsed successfully via fitz.")
            return text
    except Exception as e:
        logger.warning(f"fitz PDF parsing failed: {e}")

    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        for page in reader.pages:
            text += page.extract_text() or ""
        if text.strip():
            logger.info("PDF parsed successfully via pypdf.")
            return text
    except Exception as e:
        logger.warning(f"pypdf PDF parsing failed: {e}")

    return ""


_SKILL_ALIASES = {
    # Languages
    "Python": ("python", "py"),
    "Java": ("java",),
    "JavaScript": ("javascript", "js"),
    "TypeScript": ("typescript", "ts"),
    "Go": ("golang", "go lang", "go"),
    "C++": ("c\+\+",),
    "C": ("(?<!\w)c(?!\w)",),
    "C#": ("c#", "c-sharp"),
    "PHP": ("php",),
    "Ruby": ("ruby", "rails"),
    "Rust": ("rust",),
    "HTML": ("html", "html5"),
    "CSS": ("css", "css3"),
    "SQL": ("sql",),
    
    # Backend / Frameworks
    "FastAPI": ("fastapi", "fast api"),
    "Django": ("django",),
    "Flask": ("flask",),
    "Spring Boot": ("spring boot", "spring"),
    "Node.js": ("node\.js", "nodejs", "node"),
    "Express": ("express\.js", "expressjs", "express"),
    "GraphQL": ("graphql", "graph-ql"),
    
    # Frontend
    "React": ("react", "react\.js", "reactjs"),
    "Next.js": ("next\.js", "nextjs"),
    "Angular": ("angular", "angularjs"),
    "Vue": ("vue", "vue\.js", "vuejs"),
    "Tailwind": ("tailwind", "tailwindcss"),
    
    # AI / ML
    "Machine Learning": ("machine learning", "ml"),
    "Deep Learning": ("deep learning", "dl"),
    "NLP": ("nlp", "natural language processing"),
    "Computer Vision": ("computer vision", "cv"),
    "PyTorch": ("pytorch", "py-torch"),
    "TensorFlow": ("tensorflow", "tf"),
    "RAG": ("rag", "retrieval-augmented generation", "retrieval augmented generation"),
    "LLM": ("llm", "large language model", "llms", "large language models", "transformers"),
    
    # Databases / Storage
    "PostgreSQL": ("postgresql", "postgres"),
    "SQLite": ("sqlite",),
    "MySQL": ("mysql",),
    "MongoDB": ("mongodb", "mongo"),
    "Redis": ("redis",),
    "Milvus": ("milvus",),
    "Elasticsearch": ("elasticsearch",),
    "Cassandra": ("cassandra",),
    
    # Cloud / DevOps
    "Docker": ("docker", "containerization"),
    "Kubernetes": ("kubernetes", "k8s"),
    "AWS": ("aws", "amazon web services"),
    "Azure": ("azure",),
    "GCP": ("gcp", "google cloud"),
    "Git": ("git", "github", "gitlab"),
    "CI/CD": ("ci/cd", "continuous integration", "continuous delivery"),
    "Terraform": ("terraform",),
    
    # Systems / Architecture
    "Microservices": ("microservice", "microservices"),
    "System design": ("system design", "systems design", "software architecture"),
    "REST APIs": ("rest api", "rest apis", "restful"),
}

_KEYWORD_STOP_WORDS = {
    "and", "with", "for", "the", "a", "an", "of", "in", "to", "as",
    "developer", "engineer", "experience", "years", "year", "role", "team",
    "looking", "required", "preferred", "knowledge", "strong", "skills",
    "work", "working", "ability", "will", "should", "must", "etc",
    "including", "such", "using", "use", "based", "well", "good",
}

# ---------------------------------------------------------------------------
# Semantic layer 1 – Contextual evidence phrases
# Maps descriptive phrases found in resumes to the skill they imply.
# This lets us detect skills even when the exact keyword isn't mentioned.
# ---------------------------------------------------------------------------
_CONTEXTUAL_EVIDENCE: Dict[str, List[str]] = {
    "Python": [
        "flask app", "django project", "pip install", "pandas dataframe",
        "numpy array", "jupyter notebook", "python script", "virtualenv",
        "scikit-learn", "sklearn", "matplotlib", "seaborn",
    ],
    "JavaScript": [
        "dom manipulation", "event listener", "async await",
        "npm install", "webpack", "babel", "json api",
    ],
    "TypeScript": ["type annotations", "interface definition", "tsc compiler"],
    "React": [
        "usestate", "useeffect", "jsx", "component lifecycle",
        "react hooks", "redux", "virtual dom", "react router",
    ],
    "Node.js": [
        "npm package", "package.json", "middleware", "express server",
        "event loop", "callback", "require(", "module.exports",
    ],
    "Docker": [
        "dockerfile", "container image", "docker-compose",
        "containerized application", "docker hub", "container orchestration",
    ],
    "Kubernetes": [
        "kubectl", "pod deployment", "helm chart", "container orchestration",
        "cluster management", "ingress controller",
    ],
    "AWS": [
        "ec2 instance", "s3 bucket", "lambda function", "cloudformation",
        "dynamodb", "sagemaker", "elastic beanstalk", "iam role",
        "cloudwatch", "api gateway", "sns", "sqs",
    ],
    "Azure": [
        "azure devops", "azure functions", "blob storage",
        "azure cognitive", "azure pipeline",
    ],
    "GCP": [
        "bigquery", "cloud run", "cloud functions", "gke",
        "firebase", "pub/sub", "dataflow",
    ],
    "Machine Learning": [
        "trained a model", "model training", "feature engineering",
        "classification", "regression", "clustering", "supervised learning",
        "unsupervised learning", "cross-validation", "hyperparameter tuning",
        "random forest", "gradient boosting", "xgboost", "lightgbm",
        "accuracy", "precision", "recall", "f1 score", "confusion matrix",
        "overfitting", "underfitting", "train test split",
    ],
    "Deep Learning": [
        "neural network", "cnn", "rnn", "lstm", "transformer",
        "backpropagation", "epoch", "batch size", "dropout",
        "convolutional", "recurrent", "attention mechanism",
        "encoder decoder", "generative adversarial", "gan",
    ],
    "NLP": [
        "text classification", "sentiment analysis", "named entity recognition",
        "ner", "tokenization", "word embedding", "word2vec", "glove",
        "bert", "gpt", "language model", "text generation", "chatbot",
        "intent detection", "text mining", "topic modeling",
        "sequence to sequence", "seq2seq",
    ],
    "Computer Vision": [
        "image classification", "object detection", "image segmentation",
        "yolo", "resnet", "vgg", "opencv", "image processing",
        "face detection", "face recognition", "ocr",
    ],
    "SQL": [
        "select from", "join table", "database query", "stored procedure",
        "sql query", "relational database",
    ],
    "PostgreSQL": ["psql", "pg_dump", "postgres database"],
    "MongoDB": ["nosql database", "document store", "mongoose", "bson"],
    "Redis": ["in-memory cache", "caching layer", "key-value store"],
    "Git": [
        "version control", "pull request", "merge conflict", "branching strategy",
        "code review", "commit history",
    ],
    "CI/CD": [
        "jenkins pipeline", "github actions", "gitlab ci", "automated deployment",
        "build pipeline", "continuous deployment", "automated testing pipeline",
    ],
    "Microservices": [
        "service mesh", "api gateway", "event-driven architecture",
        "message queue", "rabbitmq", "kafka", "service discovery",
        "distributed system", "inter-service communication",
    ],
    "System design": [
        "scalability", "load balancer", "caching strategy",
        "database sharding", "horizontal scaling", "vertical scaling",
        "high availability", "fault tolerance", "cap theorem",
        "distributed systems",
    ],
    "REST APIs": [
        "http endpoints", "crud operations", "api endpoint",
        "get request", "post request", "put request", "delete request",
        "swagger", "openapi", "api documentation",
    ],
    "FastAPI": ["pydantic model", "async endpoint", "uvicorn"],
    "LLM": [
        "prompt engineering", "fine-tuning", "langchain", "llama",
        "openai api", "chat completion", "token limit", "embedding model",
        "vector database", "semantic search",
    ],
    "RAG": [
        "vector store", "document retrieval", "embedding search",
        "knowledge base retrieval", "context window", "chunk",
    ],
    "PyTorch": ["torch.nn", "tensor", "autograd", "dataloader"],
    "TensorFlow": ["keras", "tf.keras", "tensorflow lite", "saved_model"],
    "Terraform": ["infrastructure as code", "iac", "hcl"],
}

# ---------------------------------------------------------------------------
# Semantic layer 2 – Skill implication chains
# If a resume demonstrates skill A, it *implies* familiarity with skill B.
# Implication weight ranges from 0.0 to 1.0 (1.0 = full credit).
# ---------------------------------------------------------------------------
_SKILL_IMPLICATIONS: Dict[str, List[tuple]] = {
    "PyTorch": [("Deep Learning", 0.9), ("Machine Learning", 0.7), ("Python", 1.0)],
    "TensorFlow": [("Deep Learning", 0.9), ("Machine Learning", 0.7), ("Python", 1.0)],
    "Deep Learning": [("Machine Learning", 0.85)],
    "NLP": [("Machine Learning", 0.7)],
    "Computer Vision": [("Machine Learning", 0.7), ("Deep Learning", 0.6)],
    "RAG": [("LLM", 0.8), ("NLP", 0.5)],
    "LLM": [("NLP", 0.6), ("Machine Learning", 0.5)],
    "React": [("JavaScript", 0.9), ("HTML", 0.8), ("CSS", 0.7)],
    "Angular": [("TypeScript", 0.8), ("JavaScript", 0.8), ("HTML", 0.7)],
    "Vue": [("JavaScript", 0.9), ("HTML", 0.8)],
    "Next.js": [("React", 0.9), ("JavaScript", 0.9), ("Node.js", 0.5)],
    "Django": [("Python", 1.0), ("REST APIs", 0.7), ("SQL", 0.6)],
    "FastAPI": [("Python", 1.0), ("REST APIs", 0.8)],
    "Flask": [("Python", 1.0), ("REST APIs", 0.6)],
    "Spring Boot": [("Java", 1.0), ("REST APIs", 0.7), ("Microservices", 0.5)],
    "Express": [("Node.js", 0.9), ("JavaScript", 0.8), ("REST APIs", 0.7)],
    "Node.js": [("JavaScript", 0.9)],
    "Docker": [("Microservices", 0.4)],
    "Kubernetes": [("Docker", 0.8), ("Microservices", 0.6), ("System design", 0.4)],
    "Terraform": [("AWS", 0.4), ("GCP", 0.3), ("Azure", 0.3)],
    "PostgreSQL": [("SQL", 0.9)],
    "MySQL": [("SQL", 0.9)],
    "SQLite": [("SQL", 0.8)],
}

# ---------------------------------------------------------------------------
# Semantic layer 3 – Domain affinity groups
# Skills in the same domain get a partial "affinity bonus" when a resume
# demonstrates strength across the domain even if one specific skill is absent.
# ---------------------------------------------------------------------------
_DOMAIN_GROUPS: Dict[str, List[str]] = {
    "AI/ML": ["Machine Learning", "Deep Learning", "NLP", "Computer Vision",
              "PyTorch", "TensorFlow", "RAG", "LLM"],
    "Backend": ["Python", "Java", "FastAPI", "Django", "Flask", "Spring Boot",
                "Node.js", "Express", "GraphQL", "REST APIs"],
    "Frontend": ["JavaScript", "TypeScript", "React", "Angular", "Vue",
                 "Next.js", "HTML", "CSS", "Tailwind"],
    "Cloud/DevOps": ["Docker", "Kubernetes", "AWS", "Azure", "GCP",
                     "CI/CD", "Terraform", "Git"],
    "Database": ["SQL", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis",
                 "Milvus", "Elasticsearch", "Cassandra"],
    "Architecture": ["Microservices", "System design", "REST APIs"],
}


def _contains_phrase(text: str, phrase: str) -> bool:
    """Match a technology phrase without accepting a substring of another word."""
    return bool(re.search(rf"(?<!\w){re.escape(phrase.lower())}(?!\w)", text.lower()))


def _semantic_skill_match(skill: str, normalized_resume: str) -> float:
    """Return a confidence score (0.0-1.0) that the resume demonstrates *skill*.

    Combines three signals:
    1. Direct alias match → 1.0
    2. Contextual evidence phrases → 0.3-0.85 depending on how many match
    3. Implied via another skill's chain → weight from _SKILL_IMPLICATIONS
    """
    # 1) Direct alias match
    if skill in _SKILL_ALIASES:
        if any(_contains_phrase(normalized_resume, alias) for alias in _SKILL_ALIASES[skill]):
            return 1.0

    # 2) Contextual evidence
    evidence_phrases = _CONTEXTUAL_EVIDENCE.get(skill, [])
    if evidence_phrases:
        hits = sum(1 for phrase in evidence_phrases
                   if _contains_phrase(normalized_resume, phrase))
        if hits >= 3:
            return 0.85
        elif hits == 2:
            return 0.65
        elif hits == 1:
            return 0.40

    # 3) Implication chains – check if any skill that implies *this* skill
    #    is directly present in the resume
    best_implied = 0.0
    for source_skill, implications in _SKILL_IMPLICATIONS.items():
        for implied_skill, weight in implications:
            if implied_skill == skill:
                # Check if source_skill is directly in the resume
                if source_skill in _SKILL_ALIASES:
                    if any(_contains_phrase(normalized_resume, alias)
                           for alias in _SKILL_ALIASES[source_skill]):
                        best_implied = max(best_implied, weight)
    if best_implied > 0:
        return best_implied

    return 0.0


def _domain_affinity_bonus(skill: str, matched_skills_set: set,
                           required_skills_set: set) -> float:
    """Award partial credit when a candidate shows strength in the same domain.

    If ≥50% of the domain's required skills are matched, unmatched skills in
    that domain receive a 0.25 affinity bonus (capped).
    """
    if skill in matched_skills_set:
        return 0.0  # already matched

    for _domain, members in _DOMAIN_GROUPS.items():
        if skill not in members:
            continue
        domain_required = required_skills_set & set(members)
        if len(domain_required) < 2:
            continue
        domain_matched = matched_skills_set & domain_required
        ratio = len(domain_matched) / len(domain_required)
        if ratio >= 0.5:
            return 0.25
    return 0.0


def calculate_ats_match(resume_text: str, jd_text: str) -> Dict[str, Any]:
    """Calculate a repeatable, **semantically-aware** ATS match score.

    Scoring layers (deterministic and auditable):
    ┌───────────────────────────────┬────────┐
    │ Component                     │ Weight │
    ├───────────────────────────────┼────────┤
    │ Semantic skill coverage       │  55%   │
    │ Contextual keyword coverage   │  15%   │
    │ Project relevance score       │  10%   │
    │ Experience depth score        │  10%   │
    │ Domain affinity bonus         │  10%   │
    └───────────────────────────────┴────────┘

    Unlike pure keyword matching, this understands that:
    - "trained a CNN with PyTorch" → Deep Learning, ML, Python
    - "deployed on EC2 with S3" → AWS
    - "built RESTful microservices" → REST APIs, Microservices
    """
    normalized_resume = resume_text.lower()
    normalized_jd = jd_text.lower()

    # ── 1. Identify required skills from JD ──
    required_skills = [
        skill for skill, aliases in _SKILL_ALIASES.items()
        if any(_contains_phrase(normalized_jd, alias) for alias in aliases)
    ]
    # Also detect JD skills from contextual evidence in JD text
    for skill, phrases in _CONTEXTUAL_EVIDENCE.items():
        if skill not in required_skills:
            hits = sum(1 for p in phrases if _contains_phrase(normalized_jd, p))
            if hits >= 2:
                required_skills.append(skill)

    # ── 2. Semantic skill matching ──
    skill_scores: Dict[str, float] = {}
    for skill in required_skills:
        skill_scores[skill] = _semantic_skill_match(skill, normalized_resume)

    matched_skills = [s for s, score in skill_scores.items() if score >= 0.4]
    hard_matched = [s for s, score in skill_scores.items() if score >= 1.0]
    soft_matched = [s for s, score in skill_scores.items() if 0.4 <= score < 1.0]
    missing_skills = [s for s, score in skill_scores.items() if score < 0.4]

    # Weighted skill coverage (partial credit for semantic matches)
    if required_skills:
        weighted_coverage = sum(skill_scores.values()) / len(required_skills) * 100.0
    else:
        weighted_coverage = 0.0

    # ── 3. Domain affinity bonus ──
    matched_set = set(matched_skills)
    required_set = set(required_skills)
    affinity_scores = {
        skill: _domain_affinity_bonus(skill, matched_set, required_set)
        for skill in missing_skills
    }
    # Apply affinity: some "missing" skills get partial recovery
    for skill, bonus in affinity_scores.items():
        if bonus > 0:
            skill_scores[skill] = max(skill_scores.get(skill, 0), bonus)
    # Recalculate after affinity
    if required_skills:
        weighted_coverage_with_affinity = (
            sum(skill_scores.values()) / len(required_skills) * 100.0
        )
    else:
        weighted_coverage_with_affinity = 0.0
    domain_bonus = max(weighted_coverage_with_affinity - weighted_coverage, 0)

    # ── 4. Contextual keyword coverage ──
    keyword_tokens = {
        token.lower()
        for token in re.findall(r"[a-zA-Z][a-zA-Z+#.]{1,}", jd_text)
        if token.lower() not in _KEYWORD_STOP_WORDS and len(token) > 2
    }
    matched_keywords = [
        token for token in keyword_tokens
        if _contains_phrase(normalized_resume, token)
    ]
    keyword_coverage = (
        100.0 * len(matched_keywords) / len(keyword_tokens)
        if keyword_tokens else 0.0
    )

    # ── 5. Experience depth ──
    years = [
        int(v) for v in re.findall(
            r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\b", normalized_resume
        )
    ]
    experience_score = min(max(years, default=0) / 5 * 100, 100.0)
    if not years:
        # Check for implicit experience signals
        exp_signals = [
            "experience", "experienced", "worked at", "employed",
            "internship", "intern", "freelance", "contract",
        ]
        signal_count = sum(1 for s in exp_signals
                          if _contains_phrase(normalized_resume, s))
        experience_score = min(signal_count * 15.0, 60.0)

    # ── 6. Project relevance score ──
    # Count how many projects/work items mention required-skill keywords
    project_sections = re.findall(
        r"(?:project|built|developed|created|implemented|designed|architected)"
        r"[^.;]{10,120}",
        normalized_resume,
    )
    project_relevance = 0.0
    if project_sections and required_skills:
        relevant_projects = 0
        for section in project_sections:
            for skill in required_skills:
                if skill in _SKILL_ALIASES:
                    if any(_contains_phrase(section, alias)
                           for alias in _SKILL_ALIASES[skill]):
                        relevant_projects += 1
                        break
                # Also check contextual evidence in project descriptions
                for phrase in _CONTEXTUAL_EVIDENCE.get(skill, []):
                    if _contains_phrase(section, phrase):
                        relevant_projects += 1
                        break
        project_relevance = min(
            relevant_projects / max(len(project_sections), 1) * 100.0, 100.0
        )

    # ── Final composite score ──
    if required_skills:
        ats_score = (
            0.55 * weighted_coverage_with_affinity
            + 0.15 * keyword_coverage
            + 0.10 * project_relevance
            + 0.10 * experience_score
            + 0.10 * domain_bonus
        )
    else:
        ats_score = 0.70 * keyword_coverage + 0.15 * experience_score + 0.15 * project_relevance

    # Build detailed strengths and improvement suggestions
    strengths = []
    for skill in hard_matched:
        strengths.append(f"Strong match: {skill} (direct keyword evidence)")
    for skill in soft_matched:
        score = skill_scores[skill]
        if score >= 0.65:
            strengths.append(f"Good match: {skill} (contextual/implied evidence)")
        else:
            strengths.append(f"Partial match: {skill} (related experience detected)")

    improvements = []
    for skill in missing_skills:
        if affinity_scores.get(skill, 0) > 0:
            improvements.append(
                f"Strengthen {skill} – domain affinity detected but no direct evidence"
            )
        else:
            improvements.append(f"Add evidence of {skill}")

    return {
        "ats_score": round(min(max(ats_score, 0.0), 100.0), 2),
        "jd_match_percent": round(weighted_coverage_with_affinity, 2),
        "skill_coverage": round(weighted_coverage_with_affinity, 2),
        "keyword_coverage": round(keyword_coverage, 2),
        "experience_score": round(experience_score, 2),
        "project_relevance": round(project_relevance, 2),
        "domain_affinity_bonus": round(domain_bonus, 2),
        "required_skills": required_skills,
        "matched_skills": matched_skills,
        "hard_matched_skills": hard_matched,
        "soft_matched_skills": soft_matched,
        "missing_skills": missing_skills,
        "strengths": strengths,
        "potential_improvements": improvements,
        "skill_confidence": {s: round(v, 2) for s, v in skill_scores.items()},
    }



def extract_verified_skills(resume_text: str) -> List[str]:
    """Return catalogue skills present in the resume (direct + semantic)."""
    normalized = resume_text.lower()
    return [
        skill for skill in _SKILL_ALIASES
        if _semantic_skill_match(skill, normalized) >= 0.4
    ]

async def parse_and_score_llm(resume_text: str, jd_text: str) -> dict:
    """Queries Ollama to parse resume details and calculate ATS scores."""
    prompt = f"""You are an expert ATS screening system and resume parser.
Analyze the candidate's resume text and calculate an ATS match score (0 to 100) compared to the Job Description.

Candidate Resume Text:
{resume_text}

Job Description:
{jd_text}

Extract and structure the profile details, identify strengths/weaknesses/missing skills, and calculate keyword coverage.

Output MUST be a valid JSON object matching this exact schema (no other text, explanations, or markdown fences):
{{
    "candidate_name": "Full Name extracted",
    "candidate_email": "Email extracted",
    "candidate_phone": "Phone extracted",
    "ats_score": 85.0,
    "resume_summary": "Short 2-3 sentence overview of candidate's experience and fit",
    "strengths": ["Strength 1", "Strength 2"],
    "weaknesses": ["Weakness 1", "Weakness 2"],
    "missing_skills": ["Skill 1", "Skill 2"],
    "jd_match_percent": 85.0,
    "skills": ["Python", "FastAPI", "SQL"],
    "projects": [
        {{
            "title": "Project Title",
            "description": "Short description",
            "technologies": ["Tech 1", "Tech 2"]
        }}
    ],
    "experience": [
        {{
            "company": "Company Name",
            "role": "Role Name",
            "duration": "E.g. 2 years"
        }}
    ],
    "education": [
        {{
            "degree": "B.S. CS",
            "school": "University"
        }}
    ],
    "certifications": ["Cert 1"],
    "technologies": ["Docker", "Git"],
    "keyword_coverage": 70.0,
    "skill_coverage": 75.0,
    "potential_improvements": ["Add Kubernetes certifications", "Expand on RAG design decisions"]
}}
"""
    try:
        ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/generate"
        # Enrichment must not hold up a deterministic screening result for
        # nearly a minute when the optional model server is unavailable.
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(ollama_url, json={
                "model": settings.MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            })
            if resp.status_code == 200:
                result = resp.json()
                raw_text = result.get("response", "").strip()
                if not raw_text and result.get("thinking"):
                    raw_text = result.get("thinking", "").strip()
            resp = await client.post(ollama_url, json={
                "model": settings.MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            })
            if resp.status_code == 200:
                result = resp.json()
                raw_text = result.get("response", "").strip()
                if not raw_text and result.get("thinking"):
                    raw_text = result.get("thinking", "").strip()

                if raw_text.startswith("```"):
                    lines = raw_text.split("\n")
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"):
                        lines = lines[:-1]
                    raw_text = "\n".join(lines).strip()

                return json.loads(raw_text or "{}")
    except Exception as e:
        logger.error(f"Failed calling LLM server: {e}")
    
    # Fallback response structure
    return {}

async def call_notification_agent(email: str, subject: str, template: str, data: Dict[str, Any]):
    """Triggers the Notification Agent asynchronously via unified API gateway on port 8000."""
    try:
<<<<<<< HEAD
        sys_token = jwt.encode({"sub": "system", "role": "recruiter"}, settings.SECRET_KEY, algorithm="HS256")
        headers = {"Authorization": f"Bearer {sys_token}"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post("http://localhost:8000/api/v1/notify/email", json={
                "recipient_email": email,
                "subject": subject,
                "template_name": template,
                "template_data": data
            }, headers=headers)
            if resp.status_code == 200:
                logger.info(f"Email notification triggered successfully via port 8000. Delivery ID: {resp.json().get('delivery_id')}")
            else:
                logger.warning(f"Notification agent returned status {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Failed to connect to notification agent on port 8000: {e}")

async def call_rag_ingest(candidate_name: str, resume_text: str, candidate_id: str) -> Dict[str, Any]:
    """Sends candidate resume chunks to RAG Agent partition on port 8000."""
    try:
        sys_token = jwt.encode({"sub": "system", "role": "recruiter"}, settings.SECRET_KEY, algorithm="HS256")
        headers = {"Authorization": f"Bearer {sys_token}"}
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post("http://localhost:8000/api/v1/rag/ingest", json={
                "document_title": f"Resume: {candidate_name}",
                "content": resume_text,
                "category": candidate_id
            }, headers=headers)
            resp.raise_for_status()
=======
        logger.info(f"Querying model server at {ollama_url} for structured screening...")
        resp = requests.post(ollama_url, json=payload, timeout=30.0)
        if resp.status_code == 200:
>>>>>>> 6508cf6d3ba38b246f9b27202cb3f596156bd72c
            result = resp.json()
            if result.get("storage") != "milvus" or result.get("chunks_ingested", 0) <= 0:
                raise RuntimeError("RAG agent did not confirm a Milvus vector insert.")
            verification = await client.post("http://localhost:8000/api/v1/rag/retrieve", json={
                "query": f"{candidate_name} resume experience and skills",
                "category": candidate_id,
                "top_k": 1,
            }, headers=headers)
            verification.raise_for_status()
            if not verification.json().get("results"):
                raise RuntimeError("Milvus insert was not retrievable for this candidate.")
            result["retrieval_verified"] = True
            logger.info(f"RAG ingestion completed in Milvus. Chunks count: {result['chunks_ingested']}")
            return result
    except Exception as e:
        raise RuntimeError(f"RAG ingestion failed; planner will not run: {e}") from e

async def call_planner_agent(candidate_id: str, job_description_id: str, session_id: str, job_description: str) -> Dict[str, Any]:
    """Calls the Interview Planner Agent on port 8000 to generate the dynamic plan."""
    try:
        sys_token = jwt.encode({"sub": "system", "role": "recruiter"}, settings.SECRET_KEY, algorithm="HS256")
        headers = {"Authorization": f"Bearer {sys_token}"}
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post("http://localhost:8000/api/v1/planner/create", json={
                "candidate_id": candidate_id,
                "job_description_id": job_description_id,
                "session_id": session_id,
                "job_description": job_description,
            }, headers=headers)
            resp.raise_for_status()
            result = resp.json()
            logger.info(f"Interview plan generated successfully by planner agent for candidate {candidate_id}.")
            return result
    except Exception as e:
        raise RuntimeError(f"Planner generation failed: {e}") from e

async def ingest_and_plan_candidate(candidate_id: str, candidate_name: str, resume_text: str, session_id: str, job_description: str):
    """Orchestrated background task to index resume chunks in RAG and reliably trigger the planner."""
    db = SessionLocal()
    try:
        # insert_with_partition flushes before returning, so the planner can
        # immediately retrieve the accepted candidate's vectors from Milvus.
        rag_result = await call_rag_ingest(candidate_name, resume_text, candidate_id)
        resume = db.query(Resume).filter(Resume.candidate_id == candidate_id).first()
        if resume:
            report = dict(resume.parsed_json or {})
            report["rag_index"] = {"status": "stored_in_milvus", **rag_result}
            resume.parsed_json = report
            db.commit()
    except Exception as e:
        db.rollback()
        resume = db.query(Resume).filter(Resume.candidate_id == candidate_id).first()
        if resume:
            report = dict(resume.parsed_json or {})
            report["rag_index"] = {"status": "failed", "error": str(e)}
            resume.parsed_json = report
            db.commit()
        logger.warning(f"RAG indexing encountered an issue ({e}); proceeding to generate interview plan regardless.")
    finally:
        try:
            await call_planner_agent(candidate_id, "JD-SWE-AIML-EMEA-2026", session_id, job_description)
        except Exception as e:
            logger.error(f"Planner call failed inside ingest_and_plan_candidate: {e}")
        db.close()

# --- API Endpoints ---

@router.post("/api/v1/resume/screen", response_model=ScreenResultResponse)
async def screen_resume(
    file: UploadFile = File(...),
    candidate_id: str = Form(None),
    jd_text: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Candidate Uploads Resume:
    - Parses PDF text.
    - Structures profile & calculates ATS score using remote LLM.
    - Saves candidate state in DB.
    - Sets initial status to 'Pending Review' (human recruiter review required).
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported for resume screening."
        )

    # The UI advertises a 10 MB limit; enforce it at the API too.
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Resume must be 10 MB or smaller.")

    # Save file temporarily
    suffix = Path(file.filename).suffix
    with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        resume_text = extract_text_from_pdf(tmp_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    if not resume_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract text from the PDF. Please make sure it is not empty or password-protected."
        )

    # ATS comparison target
    default_jd = "Python FastAPI Backend Developer with microservices, Docker, Kubernetes, PostgreSQL, and system design experience."
    target_jd = jd_text or default_jd

    # The model enriches the profile, but score calculation stays deterministic
    # and auditable even when the model is unavailable or hallucinates a score.
    analysis = await parse_and_score_llm(resume_text, target_jd)
    scoring = calculate_ats_match(resume_text, target_jd)
    verified_skills = extract_verified_skills(resume_text)
    analysis.update({
        "ats_score": scoring["ats_score"],
        "jd_match_percent": scoring["jd_match_percent"],
        "keyword_coverage": scoring["keyword_coverage"],
        "skill_coverage": scoring["skill_coverage"],
        "missing_skills": scoring["missing_skills"],
        "strengths": scoring["strengths"],
        "potential_improvements": scoring["potential_improvements"],
        "skills": verified_skills,
        "technologies": verified_skills,
        "project_relevance": scoring.get("project_relevance", 0.0),
        "domain_affinity_bonus": scoring.get("domain_affinity_bonus", 0.0),
        "hard_matched_skills": scoring.get("hard_matched_skills", []),
        "soft_matched_skills": scoring.get("soft_matched_skills", []),
        "skill_confidence": scoring.get("skill_confidence", {}),
    })

    # Defensive parsing helpers to handle LLM format variations
    def clean_string_list(val) -> List[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if x]
        if isinstance(val, str):
            if "," in val:
                return [s.strip() for s in val.split(",") if s.strip()]
            return [val.strip()]
        return []

    def clean_dict_list(val, default_keys) -> List[Dict[str, Any]]:
        if not isinstance(val, list):
            return []
        cleaned = []
        for item in val:
            if isinstance(item, dict):
                cleaned_item = {}
                for k in default_keys:
                    v = item.get(k, "")
                    if k == "technologies":
                        if isinstance(v, list):
                            v = [str(x).strip() for x in v if x]
                        else:
                            v = [str(v).strip()] if v else []
                    cleaned_item[k] = v
                cleaned.append(cleaned_item)
            elif isinstance(item, str):
                cleaned_item = {k: "" for k in default_keys}
                cleaned_item[default_keys[0]] = item
                cleaned.append(cleaned_item)
            elif isinstance(item, list):
                txt = ", ".join([str(x) for x in item])
                cleaned_item = {k: "" for k in default_keys}
                cleaned_item[default_keys[0]] = txt
                cleaned.append(cleaned_item)
        return cleaned

    # Extract email and name directly from resume text as deterministic fallback
    extracted_email = None
    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', resume_text)
    if email_match:
        extracted_email = email_match.group(0).strip()

    email = analysis.get("candidate_email")
    if not email or "@example.com" in email:
        email = extracted_email or f"candidate_{str(uuid.uuid4())[:8]}@example.com"

    name = analysis.get("candidate_name")
    if not name or name.startswith("Candidate "):
        lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
        if lines:
            first_line = lines[0]
            if len(first_line) < 50 and "@" not in first_line and "http" not in first_line:
                name = first_line
    if not name:
        name = "Candidate " + str(uuid.uuid4())[:8]

    phone = analysis.get("candidate_phone")
    ats_score = float(analysis["ats_score"])
    summary = analysis.get("resume_summary") or (
        f"Resume matched {len(scoring['matched_skills'])} of {len(scoring['required_skills'])} required skills."
    )
    
    strengths = clean_string_list(analysis.get("strengths")) or ["No required skills were detected in the resume text"]
    weaknesses = clean_string_list(analysis.get("weaknesses"))
    missing_skills = clean_string_list(analysis.get("missing_skills"))
    skills = clean_string_list(analysis.get("skills"))
    certifications = clean_string_list(analysis.get("certifications"))
    technologies = clean_string_list(analysis.get("technologies"))
    improvements = clean_string_list(analysis.get("potential_improvements"))
    
    jd_match_percent = float(analysis["jd_match_percent"])
    keyword_cov = float(analysis["keyword_coverage"])
    skill_cov = float(analysis["skill_coverage"])

    projects = clean_dict_list(analysis.get("projects"), ["title", "description", "technologies"])
    experience = clean_dict_list(analysis.get("experience"), ["company", "role", "duration"])
    education = clean_dict_list(analysis.get("education"), ["degree", "school"])

    # 1. Save or fetch candidate
    cand_id = candidate_id or str(uuid.uuid4())
    cand = db.query(Candidate).filter((Candidate.id == cand_id) | (Candidate.email == email)).first()
    if not cand:
        cand = Candidate(
            id=cand_id,
            email=email,
            password_hash="mock_hash_for_screening",
            full_name=name
        )
        db.add(cand)
        db.commit()
        db.refresh(cand)
    else:
        # Update name if empty/changed
        cand.full_name = name
        db.commit()

    # 2. Save structured profile
    db_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == cand.id).first()
    profile_data = {
        "skills": skills,
        "projects": projects,
        "experience": experience,
        "education": education,
        "certifications": certifications
    }
    if db_profile:
        db_profile.profile_json = profile_data
    else:
        db_profile = CandidateProfile(
            candidate_id=cand.id,
            profile_json=profile_data
        )
        db.add(db_profile)
    db.commit()

    # 3. Save Resume record (Pending Review)
    parsed_report = {
        "ats_score": ats_score,
        "resume_summary": summary,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing_skills": missing_skills,
        "jd_match_percent": jd_match_percent,
        "skill_coverage": skill_cov,
        "keyword_coverage": keyword_cov,
        "potential_improvements": improvements,
        "candidate_phone": phone,
        "technologies": technologies,
        "ats_breakdown": scoring,
        "job_description": target_jd,
    }

    db_resume = db.query(Resume).filter(Resume.candidate_id == cand.id).first()
    if db_resume:
        db_resume.status = "Pending Review"
        db_resume.ats_score = ats_score
        db_resume.parsed_json = parsed_report
        db_resume.raw_text = resume_text
    else:
        db_resume = Resume(
            candidate_id=cand.id,
            status="Pending Review",
            ats_score=ats_score,
            parsed_json=parsed_report,
            raw_text=resume_text
        )
        db.add(db_resume)
    db.commit()

    return ScreenResultResponse(
        candidate_id=cand.id,
        full_name=name,
        email=email,
        phone=phone,
        ats_score=ats_score,
        resume_summary=summary,
        strengths=strengths,
        weaknesses=weaknesses,
        missing_skills=missing_skills,
        jd_match_percent=jd_match_percent,
        skills=skills,
        projects=projects,
        experience=experience,
        education=education,
        keyword_coverage=keyword_cov,
        skill_coverage=skill_cov,
        potential_improvements=improvements,
        status="Pending Review",
        ats_breakdown=scoring,
    )

@router.get("/api/v1/resume/candidates", response_model=CandidatesListResponse)
async def list_candidates(db: Session = Depends(get_db)):
    """
    Recruiter Dashboard API:
    Queries candidates, matching profiles, active interview session links, and evaluation results.
    """
    candidates = db.query(Candidate).all()
    results = []
    
    for c in candidates:
        resume = db.query(Resume).filter(Resume.candidate_id == c.id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == c.id).first()
        session = db.query(InterviewSession).filter(InterviewSession.candidate_id == c.id).first()
        
        status_val = "Resume Uploaded"
        ats_score_val = None
        summary_val = None
        skills_val = []
        projects_val = []
        experience_val = []
        education_val = []
        
        if resume:
            status_val = resume.status
            ats_score_val = resume.ats_score
            if resume.parsed_json:
                summary_val = resume.parsed_json.get("resume_summary")
        
        if profile and profile.profile_json:
            prof = profile.profile_json
            skills_val = prof.get("skills", [])
            projects_val = prof.get("projects", [])
            experience_val = prof.get("experience", [])
            education_val = prof.get("education", [])

        # Link details
        link_val = None
        email_status_val = "Not Sent"
        if session:
            if resume and resume.status == "Accepted":
                status_val = "Interview Scheduled"
            if session.status == "Completed":
                status_val = "Interview Completed"
            
            link_val = f"http://localhost:8080/conductor_ui.html?session_id={session.id}&candidate_id={c.id}"
            
            # Fetch invite email log
            elog = db.query(EmailLog).filter(EmailLog.session_id == session.id).first()
            if elog:
                email_status_val = elog.status.title()

        # Fetch scorecard
        overall_score_val = None
        recommendation_val = None
        ats_breakdown_val = {}
        if resume and resume.parsed_json:
            ats_breakdown_val = resume.parsed_json.get("ats_breakdown", {})
        if session:
            eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session.id).first()
            if eval_res:
                overall_score_val = eval_res.overall_score
                recommendation_val = eval_res.final_decision
                if eval_res.overall_score > 0:
                    status_val = "Evaluation Generated"

        results.append(CandidateItem(
            candidate_id=c.id,
            full_name=c.full_name,
            email=c.email,
            phone=resume.parsed_json.get("candidate_phone") if (resume and resume.parsed_json) else None,
            ats_score=ats_score_val,
            status=status_val,
            resume_summary=summary_val,
            skills=skills_val,
            projects=projects_val,
            experience=experience_val,
            education=education_val,
            interview_session_id=session.id if session else None,
            interview_link=link_val,
            email_status=email_status_val,
            overall_score=overall_score_val,
            hiring_recommendation=recommendation_val,
            ats_breakdown=ats_breakdown_val,
        ))
        
    return CandidatesListResponse(candidates=results)

@router.post("/api/v1/resume/decision", response_model=DecisionResponse)
async def process_decision(
    payload: DecisionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Manual Recruiter Action:
    - If Accept: Creates unique InterviewSession, sends email template, triggers RAG loader.
    - If Reject: Sets status, logs reason, sends rejection email.
    """
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
    if not cand:
        cand = Candidate(
            id=payload.candidate_id,
            email=f"candidate-{payload.candidate_id[:8]}@example.com",
            full_name="Candidate " + payload.candidate_id[:8],
            created_at=datetime.utcnow()
        )
        db.add(cand)
        db.commit()
        db.refresh(cand)

    resume = db.query(Resume).filter(Resume.candidate_id == payload.candidate_id).first()
    if not resume:
        resume = Resume(
            id=str(uuid.uuid4()),
            candidate_id=cand.id,
            file_path="/uploads/uploaded_resume.pdf",
            ats_score=85.0,
            status="Pending",
            parsed_json={"skills": ["Python", "Machine Learning", "FastAPI"], "summary": "Qualified Candidate"},
            created_at=datetime.utcnow()
        )
        db.add(resume)
        db.commit()
        db.refresh(resume)

    if payload.action not in ["Accept", "Reject"]:
        raise HTTPException(status_code=400, detail="Action must be either 'Accept' or 'Reject'.")

    # Accepting the same application twice must not schedule duplicate work or
    # overwrite a plan that is already being prepared for its active session.
    # Send invitation directly to the candidate's email (cand.email)
    candidate_email = cand.email
    recruiter_email = payload.recruiter_email or "recruiter@ai-ats.com"

    if payload.action == "Accept" and resume.status == "Accepted":
        existing_session = db.query(InterviewSession).filter(
            InterviewSession.candidate_id == cand.id,
            InterviewSession.status == "Active",
        ).first()
        if existing_session:
            return DecisionResponse(
                status="Accepted",
                candidate_id=cand.id,
                action="Accept",
                session_id=existing_session.id,
                interview_url=f"http://localhost:8000/static/index.html?session_id={existing_session.id}&candidate_id={cand.id}",
            )

    if payload.action == "Reject":
        # 1. Update status to Rejected
        resume.status = "Rejected"
        if resume.parsed_json:
            updated_json = dict(resume.parsed_json)
            updated_json["rejection_reason"] = payload.reason or "Does not meet core requirements."
            updated_json["rejected_at"] = datetime.now().isoformat()
            resume.parsed_json = updated_json
        
        db.commit()

        # 2. Trigger Rejection Email asynchronously to candidate
        email_data = {"candidate_name": cand.full_name}
        background_tasks.add_task(
            call_notification_agent,
            email=candidate_email,
            subject="Application Status",
            template="rejection",
            data=email_data
        )

        return DecisionResponse(
            status="Rejected",
            candidate_id=cand.id,
            action="Reject"
        )

    else:
        # 1. Update status to Accepted
        resume.status = "Accepted"
        db.commit()

        # 2. Generate unique session and token
        session_id = str(uuid.uuid4())
        session = db.query(InterviewSession).filter(InterviewSession.candidate_id == cand.id).first()
        if not session:
            session = InterviewSession(
                id=session_id,
                candidate_id=cand.id,
                status="Active"
            )
            db.add(session)
            db.commit()
            db.refresh(session)
        else:
            session_id = session.id

        interview_link = f"http://localhost:8000/static/index.html?session_id={session_id}&candidate_id={cand.id}"

        # 3. Trigger RAG Ingestion & Planner setup sequentially in a unified background task
        background_tasks.add_task(
            ingest_and_plan_candidate,
            candidate_id=cand.id,
            candidate_name=cand.full_name,
            resume_text=resume.raw_text or "",
            session_id=session_id,
            job_description=(resume.parsed_json or {}).get("job_description", ""),
        )

        # 4. Trigger Invitation Email asynchronously to the candidate (Jinja2 template)
        email_data = {
            "candidate_name": cand.full_name,
            "role_name": "AI/ML Software Engineer",
            "interview_date": datetime.now().strftime("%d %b %Y"),
            "start_url": interview_link
        }
        background_tasks.add_task(
            call_notification_agent,
            email=candidate_email,
            subject="Congratulations! Interview Invitation",
            template="candidate_invitation",
            data=email_data
        )

        return DecisionResponse(
            status="Accepted",
            candidate_id=cand.id,
            action="Accept",
            session_id=session_id,
            interview_url=interview_link
        )

app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8015)
