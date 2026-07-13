import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
import jwt
from datetime import datetime, timedelta

from backend.shared.config import settings
from backend.shared.database.connection import get_db
from backend.shared.models.db_models import Candidate

app = FastAPI(title="Authentication Agent")

class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class AuthResponse(BaseModel):
    access_token: str
    token_type: str
    candidate_id: str

@app.post("/api/v1/auth/signup", response_model=AuthResponse)
async def signup(payload: SignUpRequest, db: Session = Depends(get_db)):
    """
    Registers a new candidate in the database and generates a JWT.
    """
    # Check if candidate already exists
    existing = db.query(Candidate).filter(Candidate.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new candidate record (storing simple password for mock/dev)
    new_candidate = Candidate(
        name=payload.name,
        email=payload.email,
        password_hash=payload.password 
    )
    db.add(new_candidate)
    try:
        db.commit()
        db.refresh(new_candidate)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error: {str(e)}"
        )
    
    # Generate JWT
    token_data = {
        "sub": str(new_candidate.id),
        "email": new_candidate.email,
        "name": new_candidate.name,
        "exp": datetime.utcnow() + timedelta(hours=2)
    }
    token = jwt.encode(token_data, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        candidate_id=str(new_candidate.id)
    )

@app.post("/api/v1/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Authenticates a candidate and issues a JWT token.
    """
    candidate = db.query(Candidate).filter(
        Candidate.email == payload.email,
        Candidate.password_hash == payload.password
    ).first()
    
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
        
    token_data = {
        "sub": str(candidate.id),
        "email": candidate.email,
        "name": candidate.name,
        "exp": datetime.utcnow() + timedelta(hours=2)
    }
    token = jwt.encode(token_data, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        candidate_id=str(candidate.id)
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
