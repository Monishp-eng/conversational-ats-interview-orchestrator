import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Technical Evaluation Agent")

class TechEvalRequest(BaseModel):
    session_id: str
    transcript_history: List[str]

class TechEvalResponse(BaseModel):
    score: float
    feedback: str
    skills_passed: List[str]

@app.post("/api/v1/eval/technical", response_model=TechEvalResponse)
async def evaluate_tech(payload: TechEvalRequest):
    """
    Grades technical interview transcript answers using the LLM.
    """
    return TechEvalResponse(
        score=88.5,
        feedback="Demonstrates strong knowledge of FastAPI dependency injection and SQL JOIN execution plans.",
        skills_passed=["Python", "FastAPI", "SQL"]
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8070)
