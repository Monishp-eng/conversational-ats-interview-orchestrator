import sys
import os
import io
import re
import json
import logging
import requests
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, status
from pydantic import BaseModel
import pypdf
import docx

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from backend.shared.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resume_screening_agent")

app = FastAPI(title="Resume Screening Agent", version="2.5.0")

class ScreenResponse(BaseModel):
    candidate_id: str
    is_accepted: bool
    score: float
    parsed_text: str
    
    # Detailed analysis fields
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    technical_skills: List[str] = []
    soft_skills: List[str] = []
    work_experience: Optional[str] = None
    education: Optional[str] = None
    projects: List[str] = []
    certifications: List[str] = []
    achievements: List[str] = []
    matching_skills: List[str] = []
    missing_skills: List[str] = []
    strengths: List[str] = []
    weaknesses: List[str] = []
    improvement_suggestions: List[str] = []
    justification: Optional[str] = None
    
    # Granular sub-scores and selection decision
    decision: Optional[str] = None
    skills_score: Optional[float] = None
    experience_score: Optional[float] = None
    education_score: Optional[float] = None
    ats_score: Optional[float] = None

DEFAULT_JD = """We are looking for a Software Developer with experience in Python, FastAPI, relational databases (SQL/PostgreSQL), version control (Git), and containerization (Docker)."""

SYSTEM_PROMPT = """You are an expert recruiter and ATS (Applicant Tracking System). Your task is to perform an intelligent analysis of the candidate's resume based on the provided Job Description.

Analyze the resume text and the job description carefully. You must extract key details and calculate matching scores based strictly on the candidate's skills, experience, projects, education, and certifications compared to the requirements.

You must respond with a raw JSON object. Do not include any explanation or markdown formatting. The JSON object must match this schema:
{
  "name": "Candidate Name or Unknown",
  "email": "Email Address or Unknown",
  "phone": "Phone Number or Unknown",
  "technical_skills": ["Skill1", "Skill2"],
  "soft_skills": ["Skill1", "Skill2"],
  "work_experience": "Brief summary of work experience",
  "education": "Brief education summary",
  "projects": ["Project1", "Project2"],
  "certifications": ["Cert1", "Cert2"],
  "achievements": ["Achievement1"],
  "matching_skills": ["SkillA", "SkillB"],
  "missing_skills": ["SkillX", "SkillY"],
  "strengths": ["Strength1", "Strength2"],
  "weaknesses": ["Weakness1", "Weakness2"],
  "improvement_suggestions": ["Suggestion1"],
  "score": float,  // Calculated Match Score from 0 to 100 based on criteria
  "is_accepted": boolean, // true if score >= 60, false otherwise
  "justification": "Detailed explanation of why the score was given and why they are selected/rejected",
  "decision": "SELECTED" or "REJECTED",
  "skills_score": float,
  "experience_score": float,
  "education_score": float,
  "ats_score": float
}"""

# Comprehensive Technical and Soft Skills Library
LANGUAGES = ['python', 'javascript', 'typescript', 'java', 'c++', 'go', 'rust', 'c#', 'ruby', 'php', 'html', 'css', 'sql', 'nosql', 'bash', 'shell', 'kotlin', 'swift', 'scala', 'r', 'matlab']
FRAMEWORKS = ['fastapi', 'django', 'flask', 'react', 'vue', 'angular', 'next.js', 'express', 'spring', 'laravel', 'bootstrap', 'tailwind', 'jquery', 'svelte', 'nuxt', 'nest.js']
DATABASES = ['postgresql', 'postgres', 'mysql', 'sqlite', 'mongodb', 'redis', 'milvus', 'elasticsearch', 'cassandra', 'dynamodb', 'mariadb', 'oracle', 'mssql', 'firebase']
DEVOPS = ['docker', 'kubernetes', 'jenkins', 'aws', 'gcp', 'azure', 'git', 'github', 'gitlab', 'ci/cd', 'terraform', 'ansible', 'prometheus', 'grafana', 'nginx']
DATA_SCIENCE = ['pandas', 'numpy', 'tensorflow', 'pytorch', 'scikit-learn', 'nlp', 'llm', 'langchain', 'langgraph', 'keras', 'spark', 'hadoop', 'tableau', 'matplotlib', 'seaborn']
TESTING = ['selenium', 'pytest', 'postman', 'jest', 'cypress', 'cucumber', 'unittest', 'junit', 'playwright']
SOFT_SKILLS_DB = ['communication', 'teamwork', 'leadership', 'problem-solving', 'critical thinking', 'collaboration', 'mentoring', 'agile', 'scrum', 'adaptability', 'time management', 'negotiation', 'creativity']
CERTIFICATIONS_DB = ['aws certified', 'istqb', 'pmp', 'scrum master', 'cisco', 'ccna', 'comptia', 'ceh', 'itil', 'gcp certified', 'azure certified']

ALL_TECH_SKILLS = LANGUAGES + FRAMEWORKS + DATABASES + DEVOPS + DATA_SCIENCE + TESTING

def fallback_screen(text: str, jd: str) -> dict:
    logger.info("Using local dynamic parser fallback for screening...")
    text_lower = text.lower()
    jd_lower = jd.lower()
    
    # 1. Contact Info Extraction using Regex
    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
    phone_match = re.search(r'[\+]?[0-9\s\(\)\+-]{10,15}', text)
    
    email = email_match.group(0) if email_match else "Unknown"
    phone = phone_match.group(0) if phone_match else "Unknown"
    
    # Simple Name Guess
    name = "Unknown"
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if lines:
        first_line = lines[0]
        # Clean name from common formatting symbols
        first_line = re.sub(r'[^a-zA-Z\s]', '', first_line).strip()
        words = first_line.split()
        if len(words) >= 2 and len(words) <= 4:
            name = " ".join([w.capitalize() for w in words])
        else:
            # Fallback to searching words
            word_list = [w for w in re.split(r'\s+', text) if w.isalpha() and len(w) > 1]
            if len(word_list) >= 2:
                name = word_list[0].capitalize() + " " + word_list[1].capitalize()
        
    # 2. Dynamic Tech Skills Extraction
    found_tech = [s for s in ALL_TECH_SKILLS if re.search(rf'\b{re.escape(s)}\b', text_lower)]
    jd_tech = [s for s in ALL_TECH_SKILLS if re.search(rf'\b{re.escape(s)}\b', jd_lower)]
    
    if not jd_tech:
        # Default target skills if no skills could be recognized in the JD
        jd_tech = ['python', 'fastapi', 'git', 'sql']
        
    matched_skills = [s for s in jd_tech if s in found_tech]
    missing_skills = [s for s in jd_tech if s not in found_tech]
    
    skills_score = (len(matched_skills) / len(jd_tech) * 100) if jd_tech else 50.0
    
    # 3. Dynamic Soft Skills Extraction
    found_soft = [s for s in SOFT_SKILLS_DB if re.search(rf'\b{re.escape(s)}\b', text_lower)]
    if not found_soft:
        found_soft = ["communication", "adaptability"]
        
    # 4. Dynamic Years of Experience Extraction
    exp_years = 0
    exp_matches = re.findall(r'(\d+)\+?\s*years?\s*(?:of\s*)?experience', text_lower)
    if exp_matches:
        exp_years = max([int(m) for m in exp_matches if int(m) < 40])
    else:
        # Alt check near keyword experience
        alt_matches = re.findall(r'experience.*?\b(\d+)\b', text_lower)
        if alt_matches:
            exp_years = max([int(m) for m in alt_matches if int(m) < 40])
            
    if exp_years == 0:
        # Try finding single digits near tech keywords
        tech_exp = re.findall(r'\b(\d+)\b\s*years?', text_lower)
        if tech_exp:
            exp_years = max([int(m) for m in tech_exp if int(m) < 30])
            
    if exp_years == 0:
        experience_score = 10.0
        work_experience = "No professional experience years detailed."
    elif exp_years == 1:
        experience_score = 30.0
        work_experience = "Junior-level developer with 1 year of experience."
    elif exp_years <= 3:
        experience_score = 60.0
        work_experience = f"Mid-level developer with {exp_years} years of experience."
    elif exp_years <= 5:
        experience_score = 80.0
        work_experience = f"Experienced developer with {exp_years} years of experience."
    elif exp_years <= 8:
        experience_score = 90.0
        work_experience = f"Senior developer with {exp_years} years of experience."
    else:
        experience_score = 100.0
        work_experience = f"Principal/Lead developer with {exp_years} years of experience."

    # 5. Dynamic Education Level Matching
    education_score = 20.0
    education = "High school or other certification level"
    if 'phd' in text_lower or 'doctorate' in text_lower:
        education_score = 100.0
        education = "Doctorate (PhD) level qualification"
    elif 'master' in text_lower or 'm.s' in text_lower or 'mba' in text_lower or 'postgraduate' in text_lower:
        education_score = 90.0
        education = "Master's degree level qualification"
    elif 'bachelor' in text_lower or 'b.s' in text_lower or 'b.tech' in text_lower or 'undergraduate' in text_lower or 'degree' in text_lower:
        education_score = 75.0
        education = "Bachelor's degree level qualification"
    elif 'diploma' in text_lower or 'associate' in text_lower:
        education_score = 55.0
        education = "Associate degree or professional diploma"
    elif 'high school' in text_lower or 'secondary school' in text_lower:
        education_score = 40.0
        education = "High school qualification"

    # 6. ATS Compatibility Checklist Scoring
    ats_checklist = 0
    if 'skills' in text_lower or 'technologies' in text_lower or 'expertise' in text_lower:
        ats_checklist += 15
    if 'experience' in text_lower or 'work history' in text_lower or 'employment' in text_lower or 'professional background' in text_lower:
        ats_checklist += 15
    if 'education' in text_lower or 'academic' in text_lower or 'qualification' in text_lower:
        ats_checklist += 15
    if 'project' in text_lower or 'portfolio' in text_lower or 'contributions' in text_lower:
        ats_checklist += 10
    if email_match:
        ats_checklist += 15
    if phone_match:
        ats_checklist += 15
    if len(text_lower) >= 300 and len(text_lower) <= 6000:
        ats_checklist += 15
        
    ats_score = min(100.0, float(ats_checklist))

    # 7. Strengths & Weaknesses Checklist
    strengths = []
    if len(found_tech) > 5:
        strengths.append("High technical keyword coverage.")
    if exp_years >= 3:
        strengths.append(f"Demonstrated solid experience ({exp_years} years).")
    if education_score >= 75.0:
        strengths.append("Possesses a valid university degree qualification.")
    if len(found_soft) >= 3:
        strengths.append("Well-documented soft skills and collaboration competencies.")

    weaknesses = []
    if len(missing_skills) > 0:
        weaknesses.append(f"Missing required tech: {', '.join(missing_skills[:3]).upper()}")
    if exp_years < 2:
        weaknesses.append("Very limited years of professional experience.")
    if education_score < 75.0:
        weaknesses.append("Does not explicitly mention a Bachelor's or higher degree.")

    # 8. Projects and Certifications Extraction
    projects = []
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    for line in lines:
        if any(k in line.lower() for k in ['developed', 'implemented', 'built', 'deployed', 'designed']) and len(line) > 25 and len(projects) < 3:
            projects.append(line)
            
    if not projects:
        projects = ["Personal projects listed in resume text."]

    certifications = [c.upper() for c in CERTIFICATIONS_DB if re.search(rf'\b{re.escape(c)}\b', text_lower)]
    if not certifications:
        certifications = ["No specific IT certifications identified."]

    # 9. Dynamic Score combination
    overall_score = round((skills_score * 0.45) + (experience_score * 0.25) + (education_score * 0.1) + (ats_score * 0.2))
    is_accepted = overall_score >= 60
    decision = "SELECTED" if is_accepted else "REJECTED"

    justification = f"Candidate scored {overall_score}% on evaluation criteria. Matched {len(matched_skills)} of {len(jd_tech)} skills. Candidate has {exp_years} years of experience and {education}."

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "technical_skills": found_tech,
        "soft_skills": found_soft,
        "work_experience": work_experience,
        "education": education,
        "projects": projects,
        "certifications": certifications,
        "achievements": ["ATS formatted sections structured correctly."],
        "matching_skills": matched_skills,
        "missing_skills": missing_skills,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvement_suggestions": [f"Gain competencies in: {s.upper()}" for s in missing_skills] if missing_skills else ["Optimize resume formatting further."],
        "score": float(overall_score),
        "is_accepted": is_accepted,
        "justification": justification,
        "decision": decision,
        "skills_score": float(skills_score),
        "experience_score": float(experience_score),
        "education_score": float(education_score),
        "ats_score": float(ats_score)
    }

@app.post("/api/v1/resume/screen", response_model=ScreenResponse)
async def screen_resume(
    candidate_id: str = Form(...),
    file: UploadFile = File(...),
    jd_text: Optional[str] = Form(None)
):
    logger.info(f"Ingesting resume file: {file.filename} for candidate: {candidate_id}")
    
    # 1. Format validation
    ext = file.filename.split('.')[-1].lower()
    if ext not in ["pdf", "docx"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF and DOCX files are supported for resume screening"
        )
        
    # 2. Extract raw text
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded resume file is empty"
        )
        
    extracted_text = ""
    try:
        if ext == "pdf":
            pdf_file = io.BytesIO(file_bytes)
            reader = pypdf.PdfReader(pdf_file)
            for page in reader.pages:
                extracted_text += page.extract_text() or ""
        else: # docx
            docx_file = io.BytesIO(file_bytes)
            doc = docx.Document(docx_file)
            extracted_text = "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        logger.error(f"Failed to parse document: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse document structure: {str(e)}"
        )
        
    if len(extracted_text.strip()) < 15:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Extracted text is too short or empty. Ensure the document is not an image or corrupted."
        )

    # Resume Validity Check
    text_lower = extracted_text.lower()
    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', extracted_text)
    phone_match = re.search(r'[\+]?[0-9\s\(\)\+-]{10,15}', extracted_text)
    
    career_keywords = ['experience', 'education', 'work history', 'employment', 'skills', 'projects', 'certifications', 'summary', 'profile']
    matched_sections = [k for k in career_keywords if k in text_lower]
    
    if (not email_match and not phone_match) or len(matched_sections) < 2:
        logger.warning(f"Rejection: Ingested file '{file.filename}' does not exhibit typical resume structure (matched headers: {matched_sections})")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded document does not appear to be a valid resume (missing candidate contact information and standard resume section headers)."
        )

    # Use default JD if none provided
    target_jd = jd_text if jd_text else DEFAULT_JD
    
    # 3. Model integration / Fallback
    ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
    payload = {
        "model": "gemma3:4b",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Job Description:\n{target_jd}\n\nCandidate Resume:\n{extracted_text}"}
        ],
        "stream": False,
        "format": "json"
    }

    analysis = None
    try:
        logger.info(f"Querying model server at {ollama_url} for structured screening...")
        resp = requests.post(ollama_url, json=payload, timeout=30.0)
        if resp.status_code == 200:
            result = resp.json()
            msg = result.get("message", {}).get("content", "")
            if msg:
                analysis = json.loads(msg.strip())
                logger.info(f"Model generated matching score: {analysis.get('score')}%")
        else:
            logger.warning(f"Model server returned status code: {resp.status_code}. Using local fallback.")
    except Exception as e:
        logger.warning(f"Connection to model server failed: {e}. Using local fallback.")

    if not analysis:
        # Fallback heuristic screening
        analysis = fallback_screen(extracted_text, target_jd)

    # Resolve any missing sub-scores if response came from LLM without them
    is_accepted = analysis.get("is_accepted", False)
    overall_score = float(analysis.get("score", 0.0))
    decision = analysis.get("decision", "SELECTED" if is_accepted else "REJECTED")
    
    skills_score = float(analysis.get("skills_score", overall_score))
    experience_score = float(analysis.get("experience_score", 90.0 if is_accepted else 40.0))
    education_score = float(analysis.get("education_score", 100.0 if is_accepted else 50.0))
    ats_score = float(analysis.get("ats_score", 95.0 if is_accepted else 60.0))

    return ScreenResponse(
        candidate_id=candidate_id,
        is_accepted=is_accepted,
        score=overall_score,
        parsed_text=extracted_text,
        name=analysis.get("name"),
        email=analysis.get("email"),
        phone=analysis.get("phone"),
        technical_skills=analysis.get("technical_skills", []),
        soft_skills=analysis.get("soft_skills", []),
        work_experience=analysis.get("work_experience"),
        education=analysis.get("education"),
        projects=analysis.get("projects", []),
        certifications=analysis.get("certifications", []),
        achievements=analysis.get("achievements", []),
        matching_skills=analysis.get("matching_skills", []),
        missing_skills=analysis.get("missing_skills", []),
        strengths=analysis.get("strengths", []),
        weaknesses=analysis.get("weaknesses", []),
        improvement_suggestions=analysis.get("improvement_suggestions", []),
        justification=analysis.get("justification"),
        decision=decision,
        skills_score=skills_score,
        experience_score=experience_score,
        education_score=education_score,
        ats_score=ats_score
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8015)


