import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, status
from pydantic import BaseModel
import shutil

app = FastAPI(title="Resume Screening Agent")

class ScreenResponse(BaseModel):
    candidate_id: str
    is_accepted: bool
    score: float
    parsed_text: str

@app.post("/api/v1/resume/screen", response_model=ScreenResponse)
async def screen_resume(
    candidate_id: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Simulates resume upload, parsing text, calculating an ATS score,
    and routing based on the accept/reject threshold (>= 60).
    """
    # Verify file is a PDF
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported for resume screening"
        )
        
    # Simulate text extraction
    mock_extracted_text = f"""
    Candidate Resume ID: {candidate_id}
    Skills: Python, FastAPI, SQL, PostgreSQL, Docker, Git.
    Experience: 2 years Software Engineer building web microservices.
    Education: B.S. in Computer Science.
    """
    
    # Calculate a mock score
    ats_score = 85.0
    is_accepted = ats_score >= 60.0
    
    return ScreenResponse(
        candidate_id=candidate_id,
        is_accepted=is_accepted,
        score=ats_score,
        parsed_text=mock_extracted_text
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8015)
