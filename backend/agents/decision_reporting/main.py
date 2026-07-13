import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI
from pydantic import BaseModel
from typing import Dict, Any

app = FastAPI(title="Decision & Reporting Agent")

class DecisionRequest(BaseModel):
    session_id: str
    candidate_id: str
    evaluations: Dict[str, Any]

class DecisionResponse(BaseModel):
    decision: str
    overall_score: float
    report_url: str

@app.post("/api/v1/report/generate", response_model=DecisionResponse)
async def generate_report(payload: DecisionRequest):
    """
    Simulates fetching scores, synthesizing hiring recommendation, and sending emails.
    """
    return DecisionResponse(
        decision="Hire",
        overall_score=87.5,
        report_url=f"/static/reports/{payload.session_id}/report.pdf"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8090)
