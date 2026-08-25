import sys
import os
import uuid
import pytest
from pathlib import Path
from tempfile import NamedTemporaryFile
from fastapi.testclient import TestClient

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.gateway.main import app
from backend.shared.database.connection import SessionLocal
from backend.shared.models.db_models import (
    Candidate, Resume, CandidateProfile, Job, JobCriteria, UploadBatch, Application, RankingRun, RankingResult
)
from backend.shared.tasks import parse_resume_task, rank_candidates_task

client = TestClient(app)

@pytest.fixture(scope="module")
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

def test_job_creation_and_versioning(db_session):
    # Test Job Creation
    job_payload = {
        "title": "React Frontend Engineer",
        "department": "Engineering",
        "location": "Remote",
        "description": "Must have React, TypeScript, and TailwindCSS experience. Min 3 years.",
        "criteria": {
            "required_skills": ["React", "TypeScript", "TailwindCSS"],
            "preferred_skills": ["Vite", "GraphQL"],
            "min_experience": 3,
            "requirements": {
                "education": ["Bachelor"],
                "certifications": []
            },
            "score_weights": {
                "required_skills": 0.45,
                "experience": 0.20,
                "projects": 0.15,
                "preferred_skills": 0.10,
                "education": 0.10
            }
        }
    }
    
    response = client.post("/api/v1/jobs", json=job_payload)
    assert response.status_code == 201
    data = response.json()
    job_id = data["id"]
    assert data["title"] == "React Frontend Engineer"
    assert data["version"] == 1
    
    # Test Job Update / Version Preservation
    job_payload["title"] = "Senior React Frontend Engineer"
    response = client.put(f"/api/v1/jobs/{job_id}", json=job_payload)
    assert response.status_code == 200
    updated_data = response.json()
    assert updated_data["title"] == "Senior React Frontend Engineer"
    assert updated_data["version"] == 2
    
    # Verify both records are in DB
    db_job = db_session.query(Job).filter(Job.id == job_id).first()
    assert db_job is not None
    assert db_job.version == 2

def test_batch_upload_and_parse_task(db_session):
    # Create temp pdf content
    import shutil
    with NamedTemporaryFile(suffix=".pdf", delete=False) as tmp1:
        tmp1_path = tmp1.name
        
    real_pdf = r"C:\Users\Monish P\Downloads\Naga_Akshya_K_Resume.pdf"
    if os.path.exists(real_pdf):
        shutil.copy(real_pdf, tmp1_path)
        with open(tmp1_path, "ab") as f:
            f.write(uuid.uuid4().bytes)
    else:
        with open(tmp1_path, "wb") as f:
            f.write(b"%PDF-1.4 mock resume content\nKeywords: React, TypeScript, TailwindCSS, Frontend Developer\n" + uuid.uuid4().bytes)
            
    try:
        # Create a batch
        batch_id = str(uuid.uuid4())
        db_batch = UploadBatch(
            id=batch_id,
            uploader="test@example.com",
            status="Parsing",
            total_count=1,
            complete_count=0,
            failed_count=0,
            error_list=[]
        )
        db_session.add(db_batch)
        db_session.commit()
        
        # Execute parsing task synchronously to inspect duplicate hash and profile persistence
        parse_resume_task({
            "batch_id": batch_id,
            "temp_file_path": tmp1_path,
            "original_filename": "react_developer.pdf"
        })
        
        # Reload batch status
        db_session.refresh(db_batch)
        assert db_batch.status == "Completed"
        assert db_batch.complete_count == 1
        assert db_batch.failed_count == 0
        
        # Verify candidate and resume exist
        resume = db_session.query(Resume).filter(Resume.upload_batch_id == batch_id).first()
        assert resume is not None
        assert resume.parsed_json is not None
        
        candidate = db_session.query(Candidate).filter(Candidate.id == resume.candidate_id).first()
        assert candidate is not None
        
        profile = db_session.query(CandidateProfile).filter(CandidateProfile.candidate_id == candidate.id).first()
        assert profile is not None
        
        # Duplicate detection verification
        db_batch2 = UploadBatch(
            id=str(uuid.uuid4()),
            uploader="test@example.com",
            status="Parsing",
            total_count=1,
            complete_count=0,
            failed_count=0,
            error_list=[]
        )
        db_session.add(db_batch2)
        db_session.commit()
        
        # Parse the duplicate file
        parse_resume_task({
            "batch_id": db_batch2.id,
            "temp_file_path": tmp1_path,
            "original_filename": "react_developer_copy.pdf"
        })
        
        db_session.refresh(db_batch2)
        # It should complete as duplicate detected (which updates status/errors)
        assert db_batch2.status in ("Completed", "Failed")
        
    finally:
        if os.path.exists(tmp1_path):
            try:
                os.remove(tmp1_path)
            except Exception:
                pass

def test_batch_partial_failures(db_session):
    # Simulate a corrupted or invalid file type path
    batch_id = str(uuid.uuid4())
    db_batch = UploadBatch(
        id=batch_id,
        uploader="test@example.com",
        status="Parsing",
        total_count=1,
        complete_count=0,
        failed_count=0,
        error_list=[]
    )
    db_session.add(db_batch)
    db_session.commit()
    
    # Run parsing task on invalid non-existent path
    parse_resume_task({
        "batch_id": batch_id,
        "temp_file_path": "non_existent_file.pdf",
        "original_filename": "failed_resume.pdf"
    })
    
    db_session.refresh(db_batch)
    assert db_batch.status == "Failed"
    assert db_batch.failed_count == 1
    assert len(db_batch.error_list) == 1
    assert db_batch.error_list[0]["filename"] == "failed_resume.pdf"

def test_ranking_runs_and_version_preservation(db_session):
    # Ensure there is a Job criteria record in DB for the test
    job = db_session.query(Job).first()
    if not job:
        # Create a fallback job
        job = Job(
            id=str(uuid.uuid4()),
            title="Fullstack Engineer",
            department="IT",
            location="Remote",
            description="React and Python development.",
            version=1,
            status="Active"
        )
        db_session.add(job)
        db_session.commit()
        
    # Ensure JobCriteria exists
    criteria = db_session.query(JobCriteria).filter(JobCriteria.job_id == job.id).first()
    if not criteria:
        criteria = JobCriteria(
            id=str(uuid.uuid4()),
            job_id=job.id,
            version=job.version,
            required_skills=["React", "Python"],
            preferred_skills=[],
            min_experience=2,
            requirements={},
            score_weights={
                "required_skills": 0.45,
                "experience": 0.20,
                "projects": 0.15,
                "preferred_skills": 0.10,
                "education": 0.10
            }
        )
        db_session.add(criteria)
        db_session.commit()
        
    # Fetch batch
    batch = db_session.query(UploadBatch).first()
    assert batch is not None
    
    email = f"john_{uuid.uuid4().hex[:6]}@example.com"
    cand = Candidate(id=str(uuid.uuid4()), full_name="John Doe", email=email, password_hash="mock_hash")
    db_session.add(cand)
    db_session.commit()
    
    profile = CandidateProfile(
        id=str(uuid.uuid4()),
        candidate_id=cand.id,
        profile_json={
            "skills": ["React", "Python"],
            "experience": [],
            "projects": [],
            "education": []
        }
    )
    db_session.add(profile)
    
    resume = Resume(
        id=str(uuid.uuid4()),
        candidate_id=cand.id,
        file_path="mock_path.pdf",
        raw_text="React developer with Python",
        parsed_json={},
        upload_batch_id=batch.id
    )
    db_session.add(resume)
    db_session.commit()
    
    # Create Ranking Run
    run_id = str(uuid.uuid4())
    db_run = RankingRun(
        id=run_id,
        job_id=job.id,
        job_version=job.version,
        settings_used={},
        status="Pending"
    )
    db_session.add(db_run)
    db_session.commit()
    
    # Execute ranking run task synchronously
    rank_candidates_task({
        "ranking_run_id": run_id,
        "batch_id": batch.id
    })
    
    db_session.refresh(db_run)
    assert db_run.status == "Completed"
    
    # Verify ranking results exist
    results = db_session.query(RankingResult).filter(RankingResult.ranking_run_id == run_id).all()
    assert len(results) > 0
    assert results[0].score >= 0.0
    
    # Job version preservation verification: 
    # If job is modified to a new version, ranking run retains its original version.
    original_version = db_run.job_version
    job.version = job.version + 1
    db_session.commit()
    
    db_session.refresh(db_run)
    assert db_run.job_version == original_version
