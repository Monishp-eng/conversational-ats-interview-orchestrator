import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.shared.database.connection import engine, get_db
from backend.shared.models.db_models import Base, Candidate
from backend.shared.schemas.agent_schemas import (
    SignUpRequest,
    SignUpResponse,
    LoginRequest,
    LoginResponse,
    CandidateInfo,
)

from .security import hash_password, verify_password
from .jwt_handler import create_access_token, verify_access_token

app = FastAPI(title="Authentication Agent")

# Create database tables if they don't exist
Base.metadata.create_all(bind=engine)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


@app.post(
    "/api/v1/auth/signup",
    response_model=SignUpResponse,
)
async def signup(
    payload: SignUpRequest,
    db: Session = Depends(get_db),
):

    existing = (
        db.query(Candidate)
        .filter(Candidate.email == payload.email)
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    candidate = Candidate(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
    )

    db.add(candidate)
    db.commit()
    db.refresh(candidate)

    return SignUpResponse(
        candidate_id=candidate.id,
        email=candidate.email,
        full_name=candidate.full_name,
        status="registered",
    )


@app.post(
    "/api/v1/auth/login",
    response_model=LoginResponse,
)
async def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
):

    candidate = (
        db.query(Candidate)
        .filter(Candidate.email == payload.email)
        .first()
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(
        payload.password,
        candidate.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(
        {
            "sub": candidate.id,
            "email": candidate.email,
            "role": candidate.role,
        }
    )

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        candidate=CandidateInfo(
            id=candidate.id,
            email=candidate.email,
            full_name=candidate.full_name,
        ),
    )


@app.get("/api/v1/auth/session")
async def session(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):

    payload = verify_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token",
        )

    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == payload["sub"])
        .first()
    )

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found",
        )

    return {
        "authenticated": True,
        "candidate": {
            "id": candidate.id,
            "email": candidate.email,
            "full_name": candidate.full_name,
            "role": candidate.role,
        },
    }


@app.get("/api/v1/auth/test-token")
async def test_token(token: str):

    payload = verify_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token",
        )

    return payload


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8010,
    )