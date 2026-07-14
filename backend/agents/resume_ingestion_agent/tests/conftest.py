"""Shared fixtures for the entire test suite."""
import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from io import BytesIO
from httpx import AsyncClient, ASGITransport


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_resume_text():
    return """John Doe
john.doe@example.com | +1-555-0123 | linkedin.com/in/johndoe | github.com/johndoe

PROFESSIONAL SUMMARY
Experienced Software Engineer with 5 years building scalable Python backends.

EXPERIENCE
Senior Software Engineer
Acme Corp | Jan 2022 - Present
- Built REST APIs using FastAPI and Python
- Led team of 4 engineers

Software Engineer
StartupXYZ | Jun 2019 - Dec 2021
- Developed microservices using Django and PostgreSQL

EDUCATION
Bachelor of Technology in Computer Science
State University | 2015 - 2019 | GPA: 3.8

SKILLS
Python, FastAPI, Django, PostgreSQL, Docker, Kubernetes, AWS, Redis, Git

CERTIFICATIONS
AWS Certified Solutions Architect - Associate
"""


@pytest.fixture
def sample_jd_text():
    return """Senior Python Backend Engineer

Requirements:
- 4+ years of Python development experience
- Strong experience with FastAPI or Django
- PostgreSQL and Redis experience required
- Docker and Kubernetes knowledge
- AWS cloud experience preferred
- Strong communication skills
- Computer Science degree preferred
"""


@pytest.fixture
def tmp_pdf_file(tmp_path):
    """A minimal valid PDF file for testing."""
    pdf_content = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj
xref
0 4
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
trailer<</Size 4/Root 1 0 R>>
startxref
190
%%EOF"""
    p = tmp_path / "test_resume.pdf"
    p.write_bytes(pdf_content)
    return p


@pytest.fixture
def tmp_txt_file(tmp_path, sample_resume_text):
    p = tmp_path / "test_resume.txt"
    p.write_text(sample_resume_text, encoding="utf-8")
    return p


@pytest.fixture
def mock_llm_client():
    client = AsyncMock()
    client.health_check = AsyncMock(return_value=True)
    client.chat_completion = AsyncMock(return_value="""{
        "skills_score": 85.0,
        "experience_score": 80.0,
        "education_score": 75.0,
        "keyword_match_score": 82.0,
        "matching_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "AWS"],
        "missing_critical_skills": ["Redis"],
        "missing_optional_skills": [],
        "domain_fit": "Backend Engineering",
        "technology_fit": "Python/FastAPI stack",
        "role_fit": "Senior level",
        "experience_alignment": "5 years meets 4+ requirement",
        "education_alignment": "CS degree matches preference",
        "reasoning": "Strong match with 85% skills overlap and relevant experience."
    }""")
    return client
