import sys
import os
import logging
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
import jwt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Load .env into os.environ so os.getenv() picks up values like CORS_ORIGINS
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
except ImportError:
    pass

from backend.shared.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api_gateway")

app = FastAPI(title="Unified API Monolith Gateway")

# Enable Cross-Origin Resource Sharing (CORS) for frontend integration
_cors_origins_raw = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://localhost:3000"
)
_cors_origins = [o.strip() for o in _cors_origins_raw.split(",") if o.strip()]
logger.info(f"CORS allowed origins: {_cors_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# ---------------------------------------------------------------------------
# Rate limiting (Redis fixed-window counter, in-memory fallback)
# ---------------------------------------------------------------------------
RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "120"))
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

try:
    import redis as redis_lib
    _redis = redis_lib.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
    _redis.ping()
    logger.info("Rate limiter using Redis")
except Exception:
    _redis = None
    logger.warning("Redis unavailable — rate limiter using in-memory fallback")

_memory_buckets: dict = {}

def _is_rate_limited(client_key: str) -> bool:
    import time
    if _redis is not None:
        try:
            key = f"gw:ratelimit:{client_key}"
            current = _redis.incr(key)
            if current == 1:
                _redis.expire(key, RATE_LIMIT_WINDOW)
            return current > RATE_LIMIT_MAX
        except Exception:
            pass
    now = time.time()
    
    # Prune expired IP buckets if the dictionary is growing too large (prevent memory leaks)
    if len(_memory_buckets) > 5000:
        expired_keys = [k for k, (start, _) in _memory_buckets.items() if now - start > RATE_LIMIT_WINDOW]
        for k in expired_keys:
            _memory_buckets.pop(k, None)

    window_start, count = _memory_buckets.get(client_key, (now, 0))
    if now - window_start > RATE_LIMIT_WINDOW:
        window_start, count = now, 0
    count += 1
    _memory_buckets[client_key] = (window_start, count)
    return count > RATE_LIMIT_MAX

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Always let OPTIONS preflight pass through immediately (needed for CORS)
    if request.method == "OPTIONS":
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    if _is_rate_limited(client_ip):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            {"detail": "Too many requests — slow down"},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": str(RATE_LIMIT_WINDOW)},
        )
    return await call_next(request)

# Global catch-all Exception Handler to suppress raw stack traces in production
from fastapi.responses import JSONResponse
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled Exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal Server Error. Please contact support."}
    )

# ---------------------------------------------------------------------------
# JWT Extraction & Path-based Authorization Middleware
# ---------------------------------------------------------------------------
def get_candidate_from_jwt(auth_header: str) -> dict:
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header"
        )
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return {
            "id": payload.get("sub"),
            "email": payload.get("email"),
            "name": payload.get("name") or "Candidate",
            "role": payload.get("role") or "candidate"
        }
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token verification failed: {str(e)}"
        )

@app.middleware("http")
async def jwt_auth_middleware(request: Request, call_next):
    path = request.url.path
    
    # Recruiter-only paths
    recruiter_paths = [
        "/api/v1/report/candidates",
        "/api/v1/report/override-decision",
        "/api/v1/report/system-prompt",
        "/api/v1/report/weights",
        "/api/v1/planner/update",
        "/api/v1/resume/candidates",
        "/api/v1/resume/decision"
    ]
    
    is_recruiter_route = any(path == p or path.startswith(p + "/") for p in recruiter_paths)
    
    # Enforce recruiter authentication on dashboard endpoints if running in production
    if is_recruiter_route:
        if settings.ENVIRONMENT == "production":
            auth_header = request.headers.get("Authorization")
            try:
                candidate = get_candidate_from_jwt(auth_header)
                if candidate.get("role") != "recruiter":
                    return JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "Forbidden: Recruiter access required"}
                    )
                # Inject parsed headers
                headers = dict(request.scope["headers"])
                headers[b"x-candidate-id"] = candidate["id"].encode("utf-8")
                headers[b"x-candidate-email"] = candidate["email"].encode("utf-8")
                headers[b"x-candidate-name"] = candidate["name"].encode("utf-8")
                request.scope["headers"] = [(k, v) for k, v in headers.items()]
            except HTTPException as e:
                return JSONResponse(status_code=e.status_code, content={"detail": e.detail})
            except Exception as e:
                return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": f"Unauthorized: {str(e)}"})
        return await call_next(request)

    # Bypass authorization for public/non-candidate routes
    if (
        request.method == "OPTIONS"
        or path == "/"
        or path == "/health"
        or path.startswith("/docs")
        or path.startswith("/openapi.json")
        or path.startswith("/redoc")
        or path.startswith("/api/v1/auth")
        or path.startswith("/api/v1/rag")
        or path.startswith("/api/v1/notify")
        or path in ["/api/v1/resume/screen"]
        or path.startswith("/api/v1/planner")
        or path.startswith("/static")
        or path.startswith("/api/v1/interview")
        or path.startswith("/api/v1/eval")
        or path.startswith("/api/v1/report")
    ):
        return await call_next(request)
        
    auth_header = request.headers.get("Authorization")
    try:
        candidate = get_candidate_from_jwt(auth_header)
        # Inject candidate headers into incoming request scope
        headers = dict(request.scope["headers"])
        headers[b"x-candidate-id"] = candidate["id"].encode("utf-8")
        headers[b"x-candidate-email"] = candidate["email"].encode("utf-8")
        headers[b"x-candidate-name"] = candidate["name"].encode("utf-8")
        request.scope["headers"] = [(k, v) for k, v in headers.items()]
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"detail": e.detail})
    except Exception as e:
        return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": f"Unauthorized: {str(e)}"})
        
    return await call_next(request)

# ---------------------------------------------------------------------------
# Import and Merge all Microservice Routers
# ---------------------------------------------------------------------------
logger.info("Importing microservice agent applications...")

from backend.agents.auth.main import app as auth_app
from backend.agents.resume_screening.main import app as resume_app
from backend.agents.interview_planner.main import app as planner_app
from backend.agents.conversational_ai.main import app as conductor_app
from backend.agents.rag.main import app as rag_app
from backend.agents.notification.main import app as notification_app
from backend.agents.candidate_profile.main import app as profile_app
from backend.agents.communication_integrity.main import app as integrity_app
from backend.agents.technical_evaluation.main import app as tech_eval_app
from backend.agents.decision_reporting.main import app as decision_app

logger.info("Merging microservice routes into monolith router...")
app.include_router(auth_app.router)
app.include_router(resume_app.router)
app.include_router(planner_app.router)
app.include_router(conductor_app.router)
app.include_router(rag_app.router)
app.include_router(notification_app.router)
app.include_router(profile_app.router)
app.include_router(integrity_app.router)
app.include_router(tech_eval_app.router)
app.include_router(decision_app.router)

from fastapi.staticfiles import StaticFiles
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agents", "conversational_ai", "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "monolith": True,
        "loaded_services": [
            "auth", "resume", "planner", "conversational_ai", "rag", 
            "notification", "candidate_profile", "communication_integrity",
            "technical_evaluation", "decision_reporting"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
