import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from fastapi import FastAPI, Depends, HTTPException, status, Response, Request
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

from backend.agents.auth.security import hash_password, verify_password
from backend.agents.auth.jwt_handler import (
    create_access_token,
    create_refresh_token,
    verify_access_token,
)

app = FastAPI(title="Authentication Agent")

# Create database tables if they don't exist
Base.metadata.create_all(bind=engine)

def seed_default_accounts():
    db: Session = next(get_db())
    try:
        # Seed default recruiter account
        recruiter = db.query(Candidate).filter(Candidate.email == "monishpandian2006@gmail.com").first()
        if not recruiter:
            recruiter = Candidate(
                email="monishpandian2006@gmail.com",
                password_hash=hash_password("password123"),
                full_name="Monish P (Recruiter)",
                role="recruiter"
            )
            db.add(recruiter)

        # Seed default candidate account
        cand = db.query(Candidate).filter(Candidate.email == "candidate@srmist.edu.in").first()
        if not cand:
            cand = Candidate(
                email="candidate@srmist.edu.in",
                password_hash=hash_password("password123"),
                full_name="Demo Candidate",
                role="candidate"
            )
            db.add(cand)

        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

seed_default_accounts()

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

    role = payload.role
    if not role:
        recruiter_email = os.getenv("RECRUITER_EMAIL", "monishpandian2006@gmail.com").lower()
        role = "recruiter" if (payload.email.lower() == recruiter_email or payload.email.endswith("@ai-ats.com") or payload.email.endswith("@recruiter.com") or "recruiter" in payload.email.lower()) else "candidate"
    
    candidate = Candidate(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=role,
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
    response: Response,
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

    access_token = create_access_token(
        {
            "sub": candidate.id,
            "email": candidate.email,
            "role": candidate.role,
        }
    )

    refresh_token = create_refresh_token(
        {
            "sub": candidate.id,
        }
    )

    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=True,
        samesite="strict",
    )

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="strict",
    )

    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        candidate=CandidateInfo(
            id=candidate.id,
            email=candidate.email,
            full_name=candidate.full_name,
            role=candidate.role or "candidate",
        ),
    )


@app.post("/api/v1/auth/refresh")
async def refresh(
    request: Request,
    response: Response,
):

    refresh_token = request.cookies.get("refresh_token")

    if refresh_token is None:
        raise HTTPException(
            status_code=401,
            detail="Refresh token missing",
        )

    payload = verify_access_token(refresh_token)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token",
        )

    new_access_token = create_access_token(
        {
            "sub": payload["sub"],
        }
    )

    new_refresh_token = create_refresh_token(
        {
            "sub": payload["sub"],
        }
    )

    response.set_cookie(
        key="access_token",
        value=new_access_token,
        httponly=True,
        secure=True,
        samesite="strict",
    )

    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        secure=True,
        samesite="strict",
    )

    return {
        "message": "Token refreshed successfully",
    }

    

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
    from backend.shared.config import settings

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8010,
    )