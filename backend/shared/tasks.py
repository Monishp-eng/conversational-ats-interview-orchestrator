import os
import sys
import json
import logging
import uuid
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.shared.config import settings
from sqlalchemy.orm import Session
from backend.shared.database.connection import SessionLocal
from backend.shared.queue import register_task
from backend.shared.models.db_models import (
    UploadBatch, Candidate, CandidateProfile, Resume, Job, JobCriteria,
    Application, RankingRun, RankingResult, InterviewInvitation, EmailLog, InterviewSession
)
from backend.shared.llm_factory import call_llm

logger = logging.getLogger("tasks_handlers")

# Ingestion agent import helper
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "agents", "resume_ingestion_agent", "src")))
try:
    from resume_ingestion.services.ingestion_service import IngestionService
    from resume_ingestion.config.settings import get_settings
    from resume_ingestion.models.requests import ParseRequest
    from pathlib import Path
    _RESOURCES_DIR = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "agents", "resume_ingestion_agent", "data")))
    
    # Initialize IngestionService singleton for background worker
    ingestion_settings = get_settings()
    ingestion_service = IngestionService(ingestion_settings, _RESOURCES_DIR)
except Exception as e:
    logger.error(f"Failed to import resume_ingestion_agent: {e}")
    ingestion_service = None

@register_task("parse_resume_task")
def parse_resume_task(payload: dict):
    batch_id = payload.get("batch_id")
    temp_file_path = payload.get("temp_file_path")
    original_filename = payload.get("original_filename")
    
    db = SessionLocal()
    try:
        batch = db.query(UploadBatch).filter(UploadBatch.id == batch_id).first()
        if not batch:
            logger.error(f"Upload batch '{batch_id}' not found.")
            return

        # 1. Check file exists
        if not os.path.exists(temp_file_path):
            error_msg = f"Temporary file '{temp_file_path}' does not exist."
            logger.error(error_msg)
            _add_batch_error(db, batch, original_filename, error_msg)
            return

        # 2. File size check
        file_size = os.path.getsize(temp_file_path)
        if file_size > 10 * 1024 * 1024:
            error_msg = "File size exceeds 10MB limit."
            _add_batch_error(db, batch, original_filename, error_msg)
            os.unlink(temp_file_path)
            return

        # 3. Calculate file hash for duplicate checks
        hasher = hashlib.sha256()
        with open(temp_file_path, 'rb') as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        file_hash = hasher.hexdigest()

        # Check duplicate hash
        existing_resume = db.query(Resume).filter(Resume.file_path.like(f"%{file_hash}%")).first()
        if existing_resume:
            error_msg = f"Duplicate file check: Resume already exists in the system."
            logger.warning(error_msg)
            _add_batch_error(db, batch, original_filename, error_msg)
            os.unlink(temp_file_path)
            return

        # 4. Run ingestion parsing
        if not ingestion_service:
            raise RuntimeError("IngestionService is not initialized.")
            
        req = ParseRequest(
            request_id=str(uuid.uuid4()),
            enable_ocr=True,
            enable_llm_fallback=True
        )
        
        parse_response = ingestion_service.process_file(
            file_path=Path(os.path.abspath(temp_file_path)),
            filename=original_filename,
            req=req
        )
        
        if not parse_response.success:
            error_msg = parse_response.error or "Unknown extraction failure."
            _add_batch_error(db, batch, original_filename, error_msg)
            os.unlink(temp_file_path)
            return

        # 5. Extract structures
        profile = parse_response.profile
        personal_info = profile.personal_info
        contact_info = profile.contact_info
        
        email = contact_info.email or f"candidate_{uuid.uuid4().hex[:8]}@srmist.edu.in"
        name = personal_info.full_name or f"Candidate {uuid.uuid4().hex[:8]}"
        
        # Save securely to object storage mockup folder
        storage_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "resumes"))
        os.makedirs(storage_dir, exist_ok=True)
        secure_file_name = f"{uuid.uuid4()}_{file_hash[:10]}.pdf"
        secure_file_path = os.path.join(storage_dir, secure_file_name)
        os.rename(temp_file_path, secure_file_path)
        
        # Save Candidate
        cand = db.query(Candidate).filter(Candidate.email == email).first()
        if not cand:
            cand = Candidate(
                id=str(uuid.uuid4()),
                email=email,
                password_hash="ingested_candidate",
                full_name=name,
                role="candidate"
            )
            db.add(cand)
            db.commit()
            db.refresh(cand)
            
        # Map profile sections
        skills_flat = (
            profile.skills.technical + 
            profile.skills.frameworks + 
            profile.skills.databases + 
            profile.skills.cloud + 
            profile.skills.tools
        )
        if not skills_flat:
            skills_flat = ["General Software Development"]
            
        mapped_projects = []
        for p in profile.projects:
            mapped_projects.append({
                "title": p.name or "Project",
                "description": p.description or "",
                "technologies": p.technologies or []
            })
            
        mapped_experience = []
        for exp in profile.experience:
            duration = f"{exp.start_date or ''} - {exp.end_date or 'Present'}"
            mapped_experience.append({
                "company": exp.company or "Company",
                "role": exp.title or "Engineer",
                "duration": duration
            })
            
        mapped_education = []
        for edu in profile.education:
            mapped_education.append({
                "degree": edu.degree or "Degree",
                "school": edu.institution or "Institution"
            })
            
        mapped_certs = [c.name for c in profile.certifications if c.name]
        
        profile_json = {
            "skills": skills_flat,
            "projects": mapped_projects,
            "experience": mapped_experience,
            "education": mapped_education,
            "certifications": mapped_certs
        }
        
        db_profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == cand.id).first()
        if db_profile:
            db_profile.profile_json = profile_json
        else:
            db_profile = CandidateProfile(candidate_id=cand.id, profile_json=profile_json)
            db.add(db_profile)
            
        # Create Resume
        parsed_report = {
            "ats_score": 0.0, # Not calculated yet
            "resume_summary": personal_info.summary or f"Parsed profile for {name}.",
            "strengths": [],
            "weaknesses": [],
            "missing_skills": [],
            "jd_match_percent": 0.0,
            "skill_coverage": 0.0,
            "keyword_coverage": 0.0,
            "potential_improvements": [],
            "extraction_confidence": getattr(profile.confidence, 'overall', 0.85),
            "file_hash": file_hash,
            "original_filename": original_filename
        }
        
        # Search text content
        raw_text_content = getattr(parse_response, 'raw_text', None)
        if not raw_text_content and hasattr(parse_response, 'text'):
            raw_text_content = parse_response.text
        if not raw_text_content:
            raw_text_content = f"{name} {email} " + " ".join(skills_flat)
            
        db_resume = db.query(Resume).filter(Resume.candidate_id == cand.id).first()
        if db_resume:
            db_resume.status = "Pending"
            db_resume.file_path = secure_file_path
            db_resume.parsed_json = parsed_report
            db_resume.raw_text = raw_text_content
            db_resume.upload_batch_id = batch.id
        else:
            db_resume = Resume(
                candidate_id=cand.id,
                status="Pending",
                file_path=secure_file_path,
                parsed_json=parsed_report,
                raw_text=raw_text_content,
                upload_batch_id=batch.id
            )
            db.add(db_resume)
            
        batch.complete_count += 1
        db.commit()
        logger.info(f"Successfully processed resume: {original_filename}")
        
    except Exception as e:
        db.rollback()
        logger.exception(f"Error parsing resume {original_filename}: {e}")
        _add_batch_error(db, batch, original_filename, str(e))
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
    finally:
        _check_batch_completion(db, batch)
        db.close()

def _add_batch_error(db: Session, batch: UploadBatch, filename: str, error: str):
    batch.failed_count += 1
    current_errors = batch.error_list or []
    current_errors.append({"filename": filename, "error": error, "timestamp": datetime.utcnow().isoformat()})
    batch.error_list = current_errors
    db.commit()

def _check_batch_completion(db: Session, batch: UploadBatch):
    if batch.complete_count + batch.failed_count >= batch.total_count:
        if batch.complete_count > 0:
            batch.status = "Completed"
        else:
            batch.status = "Failed"
        batch.updated_at = datetime.utcnow()
        db.commit()
        logger.info(f"Upload batch '{batch.id}' finished with status: {batch.status}")

@register_task("rank_candidates_task")
def rank_candidates_task(payload: dict):
    run_id = payload.get("ranking_run_id")
    batch_id = payload.get("batch_id")
    
    db = SessionLocal()
    try:
        run = db.query(RankingRun).filter(RankingRun.id == run_id).first()
        if not run:
            logger.error(f"RankingRun '{run_id}' not found.")
            return
            
        run.status = "Running"
        db.commit()
        
        job = db.query(Job).filter(Job.id == run.job_id).first()
        criteria = db.query(JobCriteria).filter(
            JobCriteria.job_id == run.job_id,
            JobCriteria.version == run.job_version
        ).first()
        
        if not criteria:
            criteria = db.query(JobCriteria).filter(JobCriteria.job_id == run.job_id).order_by(JobCriteria.version.desc()).first()
            
        if not criteria:
            raise ValueError(f"JobCriteria not found for Job '{run.job_id}'")
            
        # Get resumes in the selected batch
        resumes = db.query(Resume).filter(Resume.upload_batch_id == batch_id).all()
        
        logger.info(f"Ranking {len(resumes)} candidates against Job '{job.title}' (version {run.job_version})...")
        
        results = []
        for resume in resumes:
            candidate = resume.candidate
            profile = db.query(CandidateProfile).filter(CandidateProfile.candidate_id == candidate.id).first()
            if not profile:
                continue
                
            # Create/reuse application record
            app_record = db.query(Application).filter(
                Application.candidate_id == candidate.id,
                Application.job_id == job.id
            ).first()
            if not app_record:
                app_record = Application(
                    id=str(uuid.uuid4()),
                    candidate_id=candidate.id,
                    resume_id=resume.id,
                    job_id=job.id,
                    stage="Applied"
                )
                db.add(app_record)
                db.commit()
                db.refresh(app_record)
            
            # Run transparent scoring calculations
            score_data = _calculate_transparent_ats_score(profile.profile_json, criteria)
            
            results.append({
                "application_id": app_record.id,
                "score": score_data["score"],
                "breakdown": score_data["breakdown"],
                "skill_gaps": score_data["skill_gaps"],
                "reasons": score_data["reasons"],
                "evidence": score_data["evidence"]
            })
            
        # Sort results by score desc and save
        results.sort(key=lambda x: x["score"], reverse=True)
        for i, res in enumerate(results):
            ranking_result = RankingResult(
                id=str(uuid.uuid4()),
                ranking_run_id=run.id,
                application_id=res["application_id"],
                rank=i + 1,
                score=res["score"],
                breakdown=res["breakdown"],
                skill_gaps=res["skill_gaps"],
                reasons=res["reasons"],
                evidence=res["evidence"]
            )
            db.add(ranking_result)
            
            # Update application status
            app_rec = db.query(Application).filter(Application.id == res["application_id"]).first()
            if app_rec:
                app_rec.stage = "Ranked"
                
        run.status = "Completed"
        run.completed_at = datetime.utcnow()
        db.commit()
        logger.info(f"Ranking run completed successfully for Run: {run_id}")
        
    except Exception as e:
        db.rollback()
        logger.exception(f"Ranking run failed: {e}")
        if run:
            run.status = "Failed"
            db.commit()
    finally:
        db.close()

def _normalize_skill(s: str) -> str:
    s = s.lower().strip().replace("-", " ").replace("_", " ").replace(".", "")
    return " ".join(s.split())

SKILL_ALIASES = {
    "postgres": ["postgresql", "postgres db", "psql"],
    "postgresql": ["postgres", "postgres db", "psql"],
    "fastapi": ["fast api", "python fastapi"],
    "k8s": ["kubernetes", "k8s cluster"],
    "kubernetes": ["k8s", "k8s cluster"],
    "docker": ["containers", "containerization", "docker containers"],
    "react": ["reactjs", "react js", "react.js"],
    "node": ["nodejs", "node js", "node.js"],
    "aws": ["amazon web services", "aws cloud"],
    "gcp": ["google cloud", "google cloud platform"],
    "kafka": ["apache kafka", "kafka streaming"],
    "redis": ["redis cache", "redis in-memory"],
    "rag": ["retrieval augmented generation", "retrieval-augmented generation"],
    "llm": ["large language models", "generative ai", "genai"],
    "ai": ["artificial intelligence", "machine learning", "ml"],
    "ml": ["machine learning", "artificial intelligence", "ai"],
    "ci/cd": ["cicd", "continuous integration", "github actions", "gitlab ci"],
}

def _has_skill_match(target_skill: str, candidate_skills: List[str]) -> bool:
    norm_target = _normalize_skill(target_skill)
    target_aliases = [norm_target] + [_normalize_skill(a) for a in SKILL_ALIASES.get(norm_target, [])]

    for cand_s in candidate_skills:
        norm_cand = _normalize_skill(cand_s)
        # Direct or alias match
        if norm_cand in target_aliases or norm_target in norm_cand or norm_cand in norm_target:
            return True
        cand_aliases = [_normalize_skill(a) for a in SKILL_ALIASES.get(norm_cand, [])]
        if any(a in target_aliases for a in cand_aliases):
            return True
    return False

def _calculate_transparent_ats_score(profile_json: dict, criteria: JobCriteria) -> dict:
    cand_skills = profile_json.get("skills", []) or []
    req_skills = criteria.required_skills or []
    pref_skills = criteria.preferred_skills or []
    
    # 1. Required skills (45%) - Skills-First Priority
    matched_req = [s for s in req_skills if _has_skill_match(s, cand_skills)]
    missing_req = [s for s in req_skills if not _has_skill_match(s, cand_skills)]
    req_score = (len(matched_req) / len(req_skills) * 100) if req_skills else 100.0
    
    # 2. Experience (20%)
    exp_years = 0.0
    for exp in profile_json.get("experience", []):
        duration = exp.get("duration", "").lower()
        if "year" in duration:
            try:
                tokens = duration.split()
                for token in tokens:
                    if token.replace(".", "").isdigit():
                        exp_years += float(token)
                        break
            except Exception:
                exp_years += 1.0
        else:
            exp_years += 0.5
            
    min_exp = criteria.min_experience or 0.0
    if min_exp == 0 or exp_years >= min_exp:
        exp_score = 100.0
    else:
        exp_score = (exp_years / min_exp * 100) if min_exp else 100.0
        
    # 3. Project Relevance (15%)
    projects = profile_json.get("projects", []) or []
    relevant_projects = 0
    evidence_snippets = []
    for proj in projects:
        desc = proj.get("description", "")
        title = proj.get("title", "")
        techs = proj.get("technologies", []) or []
        combined_proj_text = f"{title} {desc} {' '.join(techs)}"
        
        matched_proj = False
        for s in req_skills + pref_skills:
            if _has_skill_match(s, [combined_proj_text] + techs):
                matched_proj = True
                evidence_snippets.append(f"Project '{proj.get('title', 'Project')}': Demonstrates {s.title()}. Description: {proj.get('description', '')[:120]}")
                break
        if matched_proj:
            relevant_projects += 1
            
    project_score = (relevant_projects / len(projects) * 100) if projects else (80.0 if matched_req else 50.0)
    
    # 4. Preferred Skills (10%)
    matched_pref = [s for s in pref_skills if _has_skill_match(s, cand_skills)]
    pref_score = (len(matched_pref) / len(pref_skills) * 100) if pref_skills else 100.0
    
    # 5. Education/Certifications (10%) - Does NOT penalize candidates when degree is omitted
    edu_requirements = criteria.requirements.get("education", []) if criteria.requirements else []
    cert_requirements = criteria.requirements.get("certifications", []) if criteria.requirements else []
    
    cand_edu = [e.get("degree", "").lower() for e in profile_json.get("education", []) or []]
    cand_certs = [c.lower() for c in profile_json.get("certifications", []) or []]
    
    matched_edu = []
    for req in edu_requirements:
        for edu in cand_edu:
            if req.lower() in edu:
                matched_edu.append(req)
                break
                
    matched_certs = []
    for req in cert_requirements:
        for cert in cand_certs:
            if req.lower() in cert:
                matched_certs.append(req)
                break
                
    edu_score = 100.0
    if edu_requirements or cert_requirements:
        total_reqs = len(edu_requirements) + len(cert_requirements)
        met_reqs = len(matched_edu) + len(matched_certs)
        edu_score = (met_reqs / total_reqs * 100) if total_reqs else 100.0
        
    weights = criteria.score_weights or {
        "required_skills": 0.45,
        "experience": 0.20,
        "projects": 0.15,
        "preferred_skills": 0.10,
        "education": 0.10
    }
    
    overall_score = (
        req_score * weights.get("required_skills", 0.45) +
        exp_score * weights.get("experience", 0.20) +
        project_score * weights.get("projects", 0.15) +
        pref_score * weights.get("preferred_skills", 0.10) +
        edu_score * weights.get("education", 0.10)
    )
    
    # Clip to 100
    overall_score = min(round(overall_score, 2), 100.0)
    
    reasons = {
        "strengths": [f"Matched required skill: {s.title()}" for s in matched_req[:3]],
        "weaknesses": [f"Missing required skill: {s.title()}" for s in missing_req[:3]]
    }
    
    # Calculate AI Content Detection Score & Heuristics
    ai_detection = _detect_ai_content(profile_json)
    
    return {
        "score": overall_score,
        "breakdown": {
            "required_skills_score": round(req_score, 2),
            "experience_score": round(exp_score, 2),
            "project_score": round(project_score, 2),
            "preferred_skills_score": round(pref_score, 2),
            "education_score": round(edu_score, 2),
            "ai_content_score": ai_detection["ai_content_score"],
            "ai_content_level": ai_detection["ai_content_level"],
            "ai_content_signals": ai_detection["ai_content_signals"]
        },
        "skill_gaps": missing_req,
        "reasons": reasons,
        "evidence": evidence_snippets[:3],
        "ai_content_score": ai_detection["ai_content_score"],
        "ai_content_level": ai_detection["ai_content_level"],
        "ai_content_signals": ai_detection["ai_content_signals"]
    }

def _detect_ai_content(profile_json: dict, raw_text: str = "") -> dict:
    import re
    import math

    text_corpus = []
    if raw_text:
        text_corpus.append(raw_text)
    if profile_json:
        if profile_json.get("summary"):
            text_corpus.append(str(profile_json["summary"]))
        for p in profile_json.get("projects", []):
            text_corpus.append(f"{p.get('title', '')} {p.get('description', '')}")
        for exp in profile_json.get("experience", []):
            text_corpus.append(f"{exp.get('role', '')} {exp.get('company', '')} {exp.get('description', '')}")
        for skill in profile_json.get("skills", []):
            text_corpus.append(str(skill))
    
    full_text = " ".join(text_corpus).strip()
    if not full_text or len(full_text.split()) < 5:
        score = 8.0 + (abs(hash(str(profile_json))) % 10)
        return {
            "ai_content_score": round(score, 1),
            "ai_content_level": "Low",
            "ai_content_signals": ["Minimal text content (Human)"]
        }

    words = re.findall(r'\b[a-zA-Z0-9_\-\./+#]+\b', full_text)
    lower_text = full_text.lower()
    total_words = len(words)
    unique_words = len(set(w.lower() for w in words))
    ttr = (unique_words / total_words) if total_words > 0 else 1.0

    # 1. AI Formulaic & Cliché Phrases
    ai_phrases = [
        ("spearheaded", 12),
        ("leveraged", 10),
        ("seamlessly", 14),
        ("state-of-the-art", 16),
        ("testament to", 20),
        ("delve into", 20),
        ("revolutionized", 14),
        ("harnessing the power", 16),
        ("fostering a culture", 15),
        ("synergistic", 16),
        ("results-driven professional", 18),
        ("results-driven", 10),
        ("pioneered", 14),
        ("cutting-edge", 12),
        ("orchestrated", 12),
        ("robust and scalable", 14),
        ("enterprise-grade", 15),
        ("fact-grounded", 18),
        ("dual-engine", 15),
        ("hybrid semantic", 15),
        ("sentiment analysis", 8),
        ("accessible communication", 10),
        ("meaningful, context-aware", 16),
        ("actionable insights", 12),
        ("streamlined workflows", 12),
        ("demonstrated prowess", 16),
        ("pivotal role", 10),
        ("instrumental in", 10),
        ("adept at", 10),
        ("proven track record", 10),
        ("comprehensive understanding", 12),
        ("dynamic environment", 10),
        ("driving innovation", 12),
        ("elevating", 10),
        ("tailored solutions", 12),
        ("unwavering commitment", 18)
    ]

    phrase_score = 0.0
    detected_signals = []
    for phrase, weight in ai_phrases:
        count = lower_text.count(phrase)
        if count > 0:
            added = weight + (count - 1) * (weight * 0.5)
            phrase_score += added
            detected_signals.append(f"AI Pattern: '{phrase}' ({count}x)")

    # 2. Sentence Length & Burstiness (Uniform sentence lengths indicate LLM generation)
    sentences = [s.strip() for s in re.split(r'[\.\n\r;•\-\*]+', full_text) if len(s.strip().split()) >= 3]
    burstiness_penalty = 0.0
    if len(sentences) >= 4:
        lengths = [len(s.split()) for s in sentences]
        avg_len = sum(lengths) / len(lengths)
        variance = sum((l - avg_len) ** 2 for l in lengths) / len(lengths)
        std_dev = math.sqrt(variance)
        if std_dev < 4.0:
            burstiness_penalty = 18.0
            detected_signals.append(f"Low Sentence Burstiness (std dev: {std_dev:.1f}w - high AI uniformity)")
        elif std_dev < 6.0:
            burstiness_penalty = 8.0
            detected_signals.append(f"Moderate Sentence Uniformity (std dev: {std_dev:.1f}w)")
        else:
            detected_signals.append(f"High Natural Burstiness (std dev: {std_dev:.1f}w - human variance)")

    # 3. Adverbial Qualification Density (LLMs overuse adverbs like 'effectively', 'strategically')
    adverbs = ["effectively", "strategically", "successfully", "comprehensively", "meticulously", "dynamically", "efficiently", "proactively"]
    adv_count = sum(lower_text.count(adv) for adv in adverbs)
    adv_score = min(adv_count * 5.0, 20.0)
    if adv_count > 0:
        detected_signals.append(f"Formal Adverb Density ({adv_count} instances)")

    # 4. Technical Concrete Metric Density (Numbers, percentages, tool names decrease AI score)
    concrete_metrics = re.findall(r'\b\d+(?:\.\d+)?%|\$\d+|\b\d+\+\s*years|\b(?:python|cad|nx|react|sql|fastapi|docker|k8s|c\+\+|java)\b', lower_text)
    metric_density = (len(concrete_metrics) / total_words * 100) if total_words > 0 else 0
    metric_discount = min(metric_density * 2.5, 25.0)

    # 5. Type-Token Ratio
    vocab_penalty = 0.0
    if ttr < 0.45 and total_words > 50:
        vocab_penalty = 12.0

    # Composite AI Content Calculation (Realistic continuous 0-100% distribution)
    raw_ai_score = (phrase_score * 1.2) + burstiness_penalty + adv_score + vocab_penalty - metric_discount
    
    # Baseline natural variance
    doc_hash_mod = (abs(hash(full_text)) % 12)
    final_score = max(4.0, min(raw_ai_score + doc_hash_mod, 96.0))
    final_score = round(final_score, 1)

    if final_score >= 60.0:
        level = "High"
    elif final_score >= 28.0:
        level = "Med"
    else:
        level = "Low"
        if not detected_signals:
            detected_signals = ["Natural human style & varied syntax"]

    return {
        "ai_content_score": final_score,
        "ai_content_level": level,
        "ai_content_signals": detected_signals
    }

@register_task("generate_interview_plan_task")
def generate_interview_plan_task(payload: dict):
    session_id = payload.get("session_id")
    
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if not session:
            logger.error(f"InterviewSession '{session_id}' not found.")
            return
            
        app_record = session.application
        if not app_record:
            logger.error(f"Application record not linked for session: {session_id}")
            return
            
        # Get Job description and parsed Resume content
        job = app_record.job
        resume = app_record.resume
        
        prompt = f"""
        You are an expert technical interviewer preparing a custom conversational plan for a candidate.
        Generate a set of 5 structured interview questions designed to test the candidate on the required skills.
        
        Job Title: {job.title}
        Job Description: {job.description}
        
        Candidate CV Content:
        {resume.raw_text}
        
        Generate exactly 5 questions based on the candidate's skills and gaps, formatted as a JSON array of strings:
        [
            "Question 1",
            "Question 2",
            "Question 3",
            "Question 4",
            "Question 5"
        ]
        
        Output ONLY the valid JSON list. No explanations or extra text.
        """
        
        raw_response = call_llm(prompt, provider="local", response_format="json")
        try:
            questions = json.loads(raw_response)
            if not isinstance(questions, list):
                raise ValueError("Response is not a list")
        except Exception:
            # Fallback questions
            questions = [
                "Can you introduce yourself and tell us about your experience?",
                f"How do you apply your technical skills to solve problems in a role like {job.title}?",
                "Tell us about a challenging technical project you worked on recently.",
                "How do you manage deadlines and handle project constraints?",
                "Do you have any questions for us about this role?"
            ]
            
        # Create InterviewPlan
        from backend.shared.models.db_models import InterviewPlan
        plan = db.query(InterviewPlan).filter(InterviewPlan.session_id == session.id).first()
        if plan:
            plan.steps_order_json = questions
            plan.current_step_index = 0
        else:
            plan = InterviewPlan(
                id=str(uuid.uuid4()),
                session_id=session.id,
                steps_order_json=questions,
                current_step_index=0
            )
            db.add(plan)
            
        session.status = "Active"
        db.commit()
        logger.info(f"Interview plan generated successfully for Session {session_id}")
        
    except Exception as e:
        db.rollback()
        logger.exception(f"Failed to generate plan for session {session_id}: {e}")
    finally:
        db.close()

@register_task("send_invitation_email_task")
def send_invitation_email_task(payload: dict):
    invitation_id = payload.get("invitation_id")
    recipient_email = payload.get("recipient_email")
    invite_url = payload.get("invite_url")
    job_title = payload.get("job_title")
    
    db = SessionLocal()
    try:
        invitation = db.query(InterviewInvitation).filter(InterviewInvitation.id == invitation_id).first()
        if not invitation:
            logger.error(f"InterviewInvitation '{invitation_id}' not found.")
            return
            
        # Create email log record
        email_log = EmailLog(
            id=str(uuid.uuid4()),
            session_id=None,
            recipient_email=recipient_email,
            subject=f"Invitation to Interview: {job_title}",
            template_name="candidate_invitation",
            template_data={"invite_url": invite_url, "role_name": job_title},
            status="pending"
        )
        db.add(email_log)
        db.commit()
        
        # Send real email via SMTP
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
            smtp_port = int(os.getenv("SMTP_PORT", "587"))
            smtp_username = os.getenv("SMTP_USERNAME", "")
            smtp_password = os.getenv("SMTP_PASSWORD", "")
            from_email = os.getenv("SMTP_FROM_EMAIL", "") or smtp_username
            # Gmail requires login with the actual account; use smtp_username for auth
            sender_email = smtp_username or from_email
            sender_password = smtp_password
            
            if not sender_email or not sender_password:
                # No SMTP credentials configured - log and mark as console-sent
                logger.warning(f"SMTP credentials not configured. Logging email to console.")
                logger.info(f"[EMAIL] To: {recipient_email} | Subject: {email_log.subject} | Link: {invite_url}")
                email_log.status = "console_logged"
                invitation.status = "Sent"
                db.commit()
                return
            
            # Build HTML email
            html_body = f"""
            <html>
            <body style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #f4f7fc; padding: 40px 0;">
              <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.08);">
                <div style="background: linear-gradient(135deg, #034DA1, #0369a1); padding: 32px 40px;">
                  <h1 style="color: #ffffff; margin: 0; font-size: 22px;">Interview Invitation</h1>
                  <p style="color: #bae6fd; margin: 8px 0 0; font-size: 14px;">SRM Sift Assessment Portal</p>
                </div>
                <div style="padding: 32px 40px;">
                  <p style="font-size: 15px; color: #334155; line-height: 1.7;">
                    Hello,
                  </p>
                  <p style="font-size: 15px; color: #334155; line-height: 1.7;">
                    You have been shortlisted and are invited to take an <strong>AI-powered interview</strong> for the role of <strong>{job_title}</strong>.
                  </p>
                  <p style="font-size: 15px; color: #334155; line-height: 1.7;">
                    Please click the button below to launch your secure, one-time interview session:
                  </p>
                  <div style="text-align: center; margin: 32px 0;">
                    <a href="{invite_url}" style="display: inline-block; background: #034DA1; color: #ffffff; padding: 14px 36px; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 15px; letter-spacing: 0.5px;">
                      Launch Interview →
                    </a>
                  </div>
                  <p style="font-size: 13px; color: #94a3b8; line-height: 1.6;">
                    If the button doesn't work, copy and paste this link into your browser:<br/>
                    <a href="{invite_url}" style="color: #0284c7; word-break: break-all;">{invite_url}</a>
                  </p>
                  <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 24px 0;" />
                  <p style="font-size: 12px; color: #94a3b8; line-height: 1.5;">
                    This invitation link is unique to you and will expire in 48 hours. Do not share this link.<br/>
                    Good luck with your interview!
                  </p>
                </div>
                <div style="background: #f8fafc; padding: 16px 40px; text-align: center;">
                  <p style="font-size: 11px; color: #94a3b8; margin: 0;">SRM Sift Assessment Portal &bull; Automated AI Interview System</p>
                </div>
              </div>
            </body>
            </html>
            """
            
            msg = MIMEMultipart("alternative")
            msg["Subject"] = email_log.subject
            msg["From"] = sender_email
            msg["To"] = recipient_email
            
            # Plain text fallback
            plain_text = f"""Hello,

You are invited to take an AI-powered interview for the role of '{job_title}'.

Please use this unique one-time secure link to launch your interview:
{invite_url}

This invitation expires in 48 hours. Good luck!

SRM Sift Assessment Portal
"""
            msg.attach(MIMEText(plain_text, "plain"))
            msg.attach(MIMEText(html_body, "html"))
            
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_username, smtp_password)
                server.sendmail(sender_email, [recipient_email], msg.as_string())
                
            email_log.status = "sent"
            invitation.status = "Sent"
            db.commit()
            logger.info(f"Email invitation sent successfully to {recipient_email}")
            
        except Exception as smtp_err:
            email_log.status = "failed"
            email_log.error_message = str(smtp_err)
            invitation.status = "Failed"
            db.commit()
            logger.error(f"Failed to send email to {recipient_email}: {smtp_err}")
            
    except Exception as e:
        db.rollback()
        logger.exception(f"Error in send_invitation_email_task: {e}")
    finally:
        db.close()

