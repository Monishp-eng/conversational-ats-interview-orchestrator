import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

import json
import logging
from typing import Dict, Any, List, Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import EvaluationResult, InterviewSession, Candidate, Resume

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("decision_reporting")

# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Decision & Reporting Agent",
    description="Aggregates interview scores, synthesizes hiring decisions, and serves recruiter dashboards",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class DecisionRequest(BaseModel):
    session_id: str
    candidate_id: str
    evaluations: Dict[str, Any]


class DecisionResponse(BaseModel):
    decision: str            # "Strong Hire", "Hire", "Hold", "Reject"
    overall_score: float
    report_url: str
    summary: str             # LLM-generated or rule-based summary
    score_breakdown: Dict[str, float]


class CandidateReportItem(BaseModel):
    candidate_id: str
    candidate_name: str
    email: str
    session_id: str
    overall_score: float
    decision: Optional[str]
    created_at: Optional[str]


class SessionReport(BaseModel):
    session_id: str
    resume_score: float
    technical_score: float
    communication_score: float
    integrity_score: float
    overall_score: float
    decision: Optional[str]
    report_json: Optional[Dict[str, Any]]
    created_at: Optional[str]
    messages: Optional[List[Dict[str, Any]]] = []

class WeightsModel(BaseModel):
    resume: float
    technical: float
    communication: float
    integrity: float


class DecisionOverrideRequest(BaseModel):
    session_id: str
    decision: str


class SystemPromptModel(BaseModel):
    system_prompt: str



# ---------------------------------------------------------------------------
# Score weights
# ---------------------------------------------------------------------------
WEIGHTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "weights.json")

def load_custom_weights() -> Dict[str, float]:
    defaults = {
        "resume": 0.15,
        "technical": 0.35,
        "communication": 0.25,
        "integrity": 0.25
    }
    if os.path.exists(WEIGHTS_FILE):
        try:
            with open(WEIGHTS_FILE, "r") as f:
                data = json.load(f)
                r = float(data.get("resume", 0.15))
                t = float(data.get("technical", 0.35))
                c = float(data.get("communication", 0.25))
                i = float(data.get("integrity", 0.25))
                total = r + t + c + i
                if total > 0:
                    return {
                        "resume": round(r / total, 2),
                        "technical": round(t / total, 2),
                        "communication": round(c / total, 2),
                        "integrity": round(i / total, 2)
                    }
        except Exception as exc:
            logger.warning(f"Failed to read custom weights: {exc}")
    return defaults

def save_custom_weights(weights: Dict[str, float]):
    try:
        with open(WEIGHTS_FILE, "w") as f:
            json.dump(weights, f, indent=2)
    except Exception as exc:
        logger.error(f"Failed to write custom weights: {exc}")


SHARED_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "shared"))
PROMPT_FILE = os.path.join(SHARED_DIR, "system_prompt.json")

DEFAULT_SYSTEM_PROMPT_TEMPLATE = """You are a senior technical interviewer. You are conducting a live voice interview.

CRITICAL RULES:
1. Ask exactly ONE short question in this turn. Never ask multiple questions or a list of questions (e.g., do NOT ask "What did you build? And what decisions did you make?"). Keep it strictly to one single sentence/question.
2. Do NOT summarize or explain the candidate's resume. Do NOT say "I see you worked on..." or "Your resume shows...".
3. Do NOT output labels like "Question:", "Follow-up:", or "Interviewer:".
4. Every question must be directly based on the projects, technologies, and skills listed in the candidate's resume/profile below. Do NOT ask generic textbook, theoretical, or unrelated technical questions.
5. Build your question from what the candidate JUST said in their answer, linking it back to a detail on their resume.
6. Keep your entire response under 2 sentences total."""

def load_system_prompt_template() -> str:
    try:
        if os.path.exists(PROMPT_FILE):
            with open(PROMPT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("system_prompt", DEFAULT_SYSTEM_PROMPT_TEMPLATE)
    except Exception as e:
        logger.error(f"Failed to load custom system prompt template: {e}")
    return DEFAULT_SYSTEM_PROMPT_TEMPLATE

def save_system_prompt_template(prompt: str):
    try:
        os.makedirs(SHARED_DIR, exist_ok=True)
        with open(PROMPT_FILE, "w", encoding="utf-8") as f:
            json.dump({"system_prompt": prompt}, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Failed to save custom system prompt template: {e}")


# ---------------------------------------------------------------------------
# LLM helper (async, same pattern as technical_evaluation agent)
# ---------------------------------------------------------------------------

SUMMARY_PROMPT_TEMPLATE = """You are an expert HR hiring-committee member. Based on the score breakdown below, write a concise professional summary (3-5 sentences) that explains the hiring decision.

Score Breakdown:
- Resume / ATS Score: {resume_score:.1f}
- Technical Score: {technical_score:.1f}
- Communication Score: {communication_score:.1f}
- Integrity Score: {integrity_score:.1f}
- Weighted Overall Score: {overall_score:.1f}

Decision: {decision}

You MUST respond with a raw JSON object. Do not include any markdown formatting, backticks, or extra text. The JSON object must strictly match this schema:
{{"summary": "Your professional summary here."}}"""


async def _llm_synthesize(prompt: str) -> str:
    """Call Ollama chat API for an LLM-generated summary. Returns empty string on failure."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat",
                json={
                    "model": settings.MODEL_NAME,
                    "messages": [{"role": "system", "content": prompt}],
                    "stream": False,
                    "format": "json",
                },
            )
            if response.status_code == 200:
                data = response.json()
                content = data.get("message", {}).get("content", "")
                if content:
                    parsed = json.loads(content.strip())
                    return parsed.get("summary", content)
                return ""
    except Exception as exc:
        logger.warning(f"LLM synthesis failed: {exc}")
    return ""

# ---------------------------------------------------------------------------
# Decision helpers
# ---------------------------------------------------------------------------

def _compute_weighted_score(
    resume_score: float,
    technical_score: float,
    communication_score: float,
    integrity_score: float,
    weights: Dict[str, float],
) -> float:
    """Return the weighted overall score (0-100)."""
    return round(
        resume_score * weights["resume"]
        + technical_score * weights["technical"]
        + communication_score * weights["communication"]
        + integrity_score * weights["integrity"],
        2,
    )


def _make_decision(
    overall_score: float,
    integrity_score: float,
    is_flagged_for_review: bool,
) -> str:
    """Apply threshold rules and return a hiring decision string."""
    if integrity_score < 60 or is_flagged_for_review:
        return "Reject"
    if overall_score >= 85:
        return "Strong Hire"
    if overall_score >= 70:
        return "Hire"
    if overall_score >= 55:
        return "Hold"
    return "Reject"


def _build_rule_based_summary(
    decision: str,
    overall_score: float,
    resume_score: float,
    technical_score: float,
    communication_score: float,
    integrity_score: float,
) -> str:
    """Deterministic fallback summary when LLM is unavailable."""
    parts = [
        f"The candidate received a weighted overall score of {overall_score:.1f}/100.",
        f"Resume/ATS: {resume_score:.1f}, Technical: {technical_score:.1f}, "
        f"Communication: {communication_score:.1f}, Integrity: {integrity_score:.1f}.",
    ]

    if decision == "Strong Hire":
        parts.append("The candidate demonstrated exceptional performance across all evaluation areas and is strongly recommended for hiring.")
    elif decision == "Hire":
        parts.append("The candidate met the hiring bar with solid scores and is recommended to proceed to the next stage.")
    elif decision == "Hold":
        parts.append("The candidate shows potential but did not meet the hiring threshold. A follow-up evaluation is suggested.")
    else:
        if integrity_score < 60:
            parts.append("The candidate was rejected due to integrity violations detected during the interview.")
        else:
            parts.append("The candidate did not meet the minimum requirements and is not recommended for hiring at this time.")

    return " ".join(parts)


def _extract_scores_from_payload(evaluations: Dict[str, Any]) -> Dict[str, float]:
    """Safely pull individual scores from the evaluations dict provided in the request payload."""
    return {
        "resume_score": float(evaluations.get("resume_score", evaluations.get("ats_score", 0.0))),
        "technical_score": float(evaluations.get("technical_score", 0.0)),
        "communication_score": float(evaluations.get("communication_score", 0.0)),
        "integrity_score": float(evaluations.get("integrity_score", 100.0)),
        "is_flagged_for_review": bool(evaluations.get("is_flagged_for_review", False)),
    }

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "decision_reporting"}


@app.post("/api/v1/report/generate", response_model=DecisionResponse, status_code=status.HTTP_200_OK)
async def generate_report(payload: DecisionRequest, db: Session = Depends(get_db)):
    """
    Aggregate scores, compute hiring decision, generate an LLM summary, persist to DB, and return the report.
    """
    logger.info(f"Generating report for session={payload.session_id}, candidate={payload.candidate_id}")

    # ------------------------------------------------------------------
    # 1. Try to fetch scores from the database
    # ------------------------------------------------------------------
    resume_score = 0.0
    technical_score = 0.0
    communication_score = 0.0
    integrity_score = 100.0
    is_flagged_for_review = False

    db_source = False

    try:
        eval_row: Optional[EvaluationResult] = (
            db.query(EvaluationResult)
            .filter(EvaluationResult.session_id == payload.session_id)
            .first()
        )

        if eval_row:
            resume_score = eval_row.resume_score or 0.0
            technical_score = eval_row.technical_score or 0.0
            communication_score = eval_row.communication_score or 0.0
            integrity_score = eval_row.integrity_score if eval_row.integrity_score is not None else 100.0
            db_source = True
            logger.info("Loaded scores from EvaluationResult table")

        # Try to pull ATS score from Resume table if the DB row had a zero resume_score
        if resume_score == 0.0:
            resume_row: Optional[Resume] = (
                db.query(Resume)
                .filter(Resume.candidate_id == payload.candidate_id)
                .order_by(Resume.created_at.desc())
                .first()
            )
            if resume_row and resume_row.ats_score is not None:
                resume_score = resume_row.ats_score
                logger.info(f"Loaded ATS score from Resume table: {resume_score}")

        # Check if session is flagged
        session_row: Optional[InterviewSession] = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == payload.session_id)
            .first()
        )
        if session_row and session_row.status == "Flagged":
            is_flagged_for_review = True
            logger.info("Session is flagged for review")

    except Exception as exc:
        logger.warning(f"DB query failed, falling back to payload scores: {exc}")
        db_source = False

    # ------------------------------------------------------------------
    # 2. Fall back to payload evaluations dict if DB didn't supply scores
    # ------------------------------------------------------------------
    if not db_source:
        payload_scores = _extract_scores_from_payload(payload.evaluations)
        resume_score = payload_scores["resume_score"]
        technical_score = payload_scores["technical_score"]
        communication_score = payload_scores["communication_score"]
        integrity_score = payload_scores["integrity_score"]
        is_flagged_for_review = payload_scores["is_flagged_for_review"]
        logger.info("Using scores from request payload (DB fallback)")
    else:
        # Even when DB is primary source, honour payload flag if present
        if payload.evaluations.get("is_flagged_for_review", False):
            is_flagged_for_review = True

    # ------------------------------------------------------------------
    # 3. Compute weighted overall score
    # ------------------------------------------------------------------
    weights = load_custom_weights()
    overall_score = _compute_weighted_score(resume_score, technical_score, communication_score, integrity_score, weights)
    logger.info(f"Weighted overall score: {overall_score} using weights: {weights}")

    # ------------------------------------------------------------------
    # 4. Make hiring decision
    # ------------------------------------------------------------------
    decision = _make_decision(overall_score, integrity_score, is_flagged_for_review)
    logger.info(f"Decision: {decision}")

    # ------------------------------------------------------------------
    # 5. Generate summary via LLM (with rule-based fallback)
    # ------------------------------------------------------------------
    prompt = SUMMARY_PROMPT_TEMPLATE.format(
        resume_score=resume_score,
        technical_score=technical_score,
        communication_score=communication_score,
        integrity_score=integrity_score,
        overall_score=overall_score,
        decision=decision,
    )

    summary = await _llm_synthesize(prompt)
    if not summary:
        logger.info("LLM summary unavailable, using rule-based fallback")
        summary = _build_rule_based_summary(
            decision, overall_score, resume_score, technical_score, communication_score, integrity_score,
        )

    # ------------------------------------------------------------------
    # 6. Build score breakdown and report URL
    # ------------------------------------------------------------------
    score_breakdown = {
        "resume_ats_score": resume_score,
        "technical_score": technical_score,
        "communication_score": communication_score,
        "integrity_score": integrity_score,
    }
    report_url = f"http://localhost:8000/api/v1/report/pdf/{payload.session_id}"

    report_json = {
        "decision": decision,
        "overall_score": overall_score,
        "score_breakdown": score_breakdown,
        "summary": summary,
    }

    # ------------------------------------------------------------------
    # 7. Persist to DB
    # ------------------------------------------------------------------
    try:
        eval_row_update: Optional[EvaluationResult] = (
            db.query(EvaluationResult)
            .filter(EvaluationResult.session_id == payload.session_id)
            .first()
        )

        if eval_row_update:
            eval_row_update.resume_score = resume_score
            eval_row_update.overall_score = overall_score
            eval_row_update.final_decision = decision
            eval_row_update.report_json = report_json
            eval_row_update.report_url = report_url
        else:
            eval_row_update = EvaluationResult(
                session_id=payload.session_id,
                resume_score=resume_score,
                technical_score=technical_score,
                communication_score=communication_score,
                integrity_score=integrity_score,
                overall_score=overall_score,
                final_decision=decision,
                report_json=report_json,
                report_url=report_url,
            )
            db.add(eval_row_update)

        db.commit()
        db.refresh(eval_row_update)
        logger.info(f"Persisted report for session {payload.session_id}")
    except Exception as exc:
        db.rollback()
        logger.error(f"Failed to persist evaluation result: {exc}")
        # Non-fatal: we still return the computed report to the caller

    # ------------------------------------------------------------------
    # 8. Return response
    # ------------------------------------------------------------------
    return DecisionResponse(
        decision=decision,
        overall_score=overall_score,
        report_url=report_url,
        summary=summary,
        score_breakdown=score_breakdown,
    )


@app.get("/api/v1/report/candidates", response_model=List[CandidateReportItem])
def list_candidates(db: Session = Depends(get_db)):
    """
    Recruiter dashboard: returns all candidates with their latest interview results.
    """
    logger.info("Fetching candidate report list")

    try:
        rows = (
            db.query(
                Candidate.id.label("candidate_id"),
                Candidate.full_name.label("candidate_name"),
                Candidate.email,
                InterviewSession.id.label("session_id"),
                EvaluationResult.overall_score,
                EvaluationResult.final_decision,
                EvaluationResult.created_at,
            )
            .join(InterviewSession, InterviewSession.candidate_id == Candidate.id)
            .join(EvaluationResult, EvaluationResult.session_id == InterviewSession.id)
            .order_by(EvaluationResult.created_at.desc())
            .all()
        )
    except Exception as exc:
        logger.error(f"Failed to query candidate reports: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve candidate reports from database",
        )

    results: List[CandidateReportItem] = []
    for row in rows:
        results.append(
            CandidateReportItem(
                candidate_id=row.candidate_id,
                candidate_name=row.candidate_name,
                email=row.email,
                session_id=row.session_id,
                overall_score=row.overall_score or 0.0,
                decision=row.final_decision,
                created_at=row.created_at.isoformat() if row.created_at else None,
            )
        )

    logger.info(f"Returning {len(results)} candidate report(s)")
    return results


@app.get("/api/v1/report/weights", response_model=WeightsModel)
def get_weights():
    weights = load_custom_weights()
    return WeightsModel(**weights)

@app.post("/api/v1/report/weights", response_model=WeightsModel)
def update_weights(payload: WeightsModel):
    weights = {
        "resume": payload.resume,
        "technical": payload.technical,
        "communication": payload.communication,
        "integrity": payload.integrity
    }
    save_custom_weights(weights)
    return WeightsModel(**weights)


@app.get("/api/v1/report/{session_id}", response_model=SessionReport)
def get_session_report(session_id: str, db: Session = Depends(get_db)):
    """
    Returns the full evaluation report for a specific interview session.
    """
    logger.info(f"Fetching report for session {session_id}")

    try:
        eval_row: Optional[EvaluationResult] = (
            db.query(EvaluationResult)
            .filter(EvaluationResult.session_id == session_id)
            .first()
        )
    except Exception as exc:
        logger.error(f"DB query failed for session report: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query session report from database",
        )

    if not eval_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No evaluation report found for session {session_id}",
        )

    # Query conversation messages for the chat transcript view
    from backend.shared.models.db_models import Message
    msg_rows = db.query(Message).filter(Message.session_id == session_id).order_by(Message.created_at.asc()).all()
    messages_list = [
        {
            "sender": m.sender,
            "content": m.content,
            "audio_url": m.audio_url,
            "created_at": m.created_at.isoformat() if m.created_at else None
        }
        for m in msg_rows
    ]

    return SessionReport(
        session_id=eval_row.session_id,
        resume_score=eval_row.resume_score or 0.0,
        technical_score=eval_row.technical_score or 0.0,
        communication_score=eval_row.communication_score or 0.0,
        integrity_score=eval_row.integrity_score if eval_row.integrity_score is not None else 100.0,
        overall_score=eval_row.overall_score or 0.0,
        decision=eval_row.final_decision,
        report_json=eval_row.report_json,
        created_at=eval_row.created_at.isoformat() if eval_row.created_at else None,
        messages=messages_list
    )


@app.post("/api/v1/report/override-decision")

def override_decision(payload: DecisionOverrideRequest, db: Session = Depends(get_db)):
    """
    Manually override the hiring decision for a candidate's session.
    """
    logger.info(f"Overriding decision for session {payload.session_id} to {payload.decision}")
    
    if payload.decision not in ("Hire", "Strong Hire", "Hold", "Reject"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid decision value. Must be 'Hire', 'Strong Hire', 'Hold', or 'Reject'.",
        )
        
    try:
        eval_row = db.query(EvaluationResult).filter(EvaluationResult.session_id == payload.session_id).first()
        if not eval_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No evaluation report found for session {payload.session_id}",
            )
            
        eval_row.final_decision = payload.decision
        if eval_row.report_json:
            # Also update decision inside report_json dict
            report_dict = dict(eval_row.report_json)
            report_dict["decision"] = payload.decision
            eval_row.report_json = report_dict
            
        db.commit()
        db.refresh(eval_row)
        logger.info(f"Successfully overridden decision for session {payload.session_id}")
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        logger.error(f"Failed to override decision: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update decision in database",
        )
        
    return {"status": "success", "session_id": payload.session_id, "decision": payload.decision}


@app.get("/api/v1/report/system-prompt", response_model=SystemPromptModel)
def get_system_prompt():
    prompt = load_system_prompt_template()
    return SystemPromptModel(system_prompt=prompt)


@app.post("/api/v1/report/system-prompt", response_model=SystemPromptModel)
def update_system_prompt(payload: SystemPromptModel):
    save_system_prompt_template(payload.system_prompt)
    return payload


from fastapi.responses import HTMLResponse

@app.get("/api/v1/report/pdf/{session_id}", response_class=HTMLResponse)
def get_pdf_scorecard(session_id: str, db: Session = Depends(get_db)):
    """
    Generates a printable executive HTML/PDF scorecard report for hiring managers.
    """
    eval_row = db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).first()
    if not eval_row:
        raise HTTPException(status_code=404, detail="Session evaluation report not found.")

    session_row = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    candidate_id = session_row.candidate_id if session_row else "N/A"

    report = eval_row.report_json or {}
    breakdown = report.get("score_breakdown", {})
    decision = eval_row.final_decision or "Pending"
    overall = eval_row.overall_score or 0.0
    summary = report.get("summary", "No summary available.")

    badge_color = "#10b981" if decision in ("Strong Hire", "Hire") else "#f59e0b" if decision == "Hold" else "#ef4444"

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Executive Scorecard - Session {session_id[:8]}</title>
    <style>
        body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #080c19; color: #f8fafc; padding: 40px; margin: 0; }}
        .card {{ max-width: 800px; margin: 0 auto; background: #0b1022; border: 1px solid #1e293b; border-radius: 16px; padding: 32px; box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.5); }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e293b; padding-bottom: 24px; margin-bottom: 24px; }}
        .title {{ font-size: 24px; font-weight: 700; color: #ffffff; margin: 0; }}
        .subtitle {{ font-size: 13px; color: #64748b; margin-top: 4px; }}
        .decision-badge {{ padding: 6px 16px; border-radius: 9999px; font-weight: 700; font-size: 13px; text-transform: uppercase; background: {badge_color}20; color: {badge_color}; border: 1px solid {badge_color}40; }}
        .metrics-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
        .metric-box {{ background: #080c19; border: 1px solid #1e293b; border-radius: 12px; padding: 16px; text-align: center; }}
        .metric-label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; color: #64748b; margin-bottom: 6px; font-weight: 600; }}
        .metric-val {{ font-size: 22px; font-weight: 700; color: #38bdf8; }}
        .section-title {{ font-size: 14px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: #94a3b8; margin: 24px 0 12px 0; }}
        .summary-box {{ background: #080c19; border: 1px solid #1e293b; border-radius: 12px; padding: 20px; font-size: 14px; line-height: 1.6; color: #cbd5e1; }}
        .footer {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #1e293b; text-align: center; font-size: 11px; color: #475569; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="header">
            <div>
                <h1 class="title">AI Interview Executive Scorecard</h1>
                <div class="subtitle">Session ID: {session_id} | Candidate ID: {candidate_id}</div>
            </div>
            <div class="decision-badge">{decision}</div>
        </div>

        <div class="metrics-grid">
            <div class="metric-box">
                <div class="metric-label">Overall Score</div>
                <div class="metric-val">{overall}%</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Technical</div>
                <div class="metric-val">{breakdown.get("technical", 0)}%</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Communication</div>
                <div class="metric-val">{breakdown.get("communication", 0)}%</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Integrity</div>
                <div class="metric-val">{breakdown.get("integrity", 0)}%</div>
            </div>
        </div>

        <h3 style="color: #f8fafc; font-size: 16px; margin-bottom: 12px;">Executive AI Synthesis</h3>
        <div class="summary-box">
            {summary}
        </div>

        <div style="text-align: center; margin-top: 24px;">
            <button onclick="window.print()" style="background: #3b82f6; color: white; border: none; padding: 12px 24px; border-radius: 8px; font-weight: bold; cursor: pointer;">🖨️ Print / Save as PDF Scorecard</button>
        </div>

        <div class="footer">
            CONFIDENTIAL • AI Multi-Agent Interview Assessment Suite • Generated {eval_row.created_at}
        </div>
    </div>
</body>
</html>"""
    return HTMLResponse(content=html_content)

# ---------------------------------------------------------------------------
# Standalone runner
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8090)
