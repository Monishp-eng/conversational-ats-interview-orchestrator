import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Coding Assessment Agent")

class CodeEvalRequest(BaseModel):
    session_id: str
    code_submission: str
    language: str

class CodeEvalResponse(BaseModel):
    passed_tests: int
    total_tests: int
    score: float
    stdout: str
    feedback: str

@app.post("/api/v1/eval/coding", response_model=CodeEvalResponse)
async def evaluate_code(payload: CodeEvalRequest):
    """
    Simulates loading assertions, running candidate code, and checking outputs.
    """
    return CodeEvalResponse(
        passed_tests=5,
        total_tests=5,
        score=100.0,
        stdout="All assertions passed in 12ms.",
        feedback="Code is efficient, utilizes list comprehensions correctly, and handles edge cases."
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
