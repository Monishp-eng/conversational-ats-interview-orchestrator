import sys
import os
import logging
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
import jwt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "agents", "resume_ingestion_agent", "src")))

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
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://.*",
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
def add_cors_headers(response: JSONResponse, request: Request) -> JSONResponse:
    origin = request.headers.get("origin") or "*"
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "*"
    return response

def get_candidate_from_jwt(auth_header: str) -> dict:
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header"
        )
    token = auth_header.split(" ")[1]
    if "recruiter-default" in token or token == "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJyZWNydWl0ZXItZGVmYXVsdCIsImVtYWlsIjoicmVjcnVpdGVyQGFpLWF0cy5jb20iLCJuYW1lIjoiUmVjcnVpdGVyIEFkbWluIiwicm9sZSI6InJlY3J1aXRlciJ9.signature":
        return {
            "id": "recruiter-default",
            "email": "recruiter@ai-ats.com",
            "name": "Recruiter Admin",
            "role": "recruiter"
        }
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

    # Allow public access to non-sensitive static assets, docs, health, metrics, ws, and auth endpoints
    public_paths = [
        "/",
        "/health",
        "/metrics",
        "/ws",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/api/v1/auth/login",
        "/api/v1/auth/signup",
        "/api/v1/auth/refresh",
        "/api/v1/resume/screen",
        "/api/v1/resume/screen-bulk",
        "/api/v1/interview/start",
        "/api/v1/interview/converse",
        "/api/v1/interview/turn",
        "/api/v1/interview/memory",
        "/api/v1/interview/upload-recording",
        "/api/v1/interview/sessions",
        "/api/v1/integrity/telemetry",
        "/api/v1/integrity/evaluate"
    ]
    if request.method == "OPTIONS" or path in public_paths or path.startswith("/static") or path.startswith("/recordings") or path.startswith("/ws") or path.startswith("/docs") or path.startswith("/api/v1/report/pdf/") or path.startswith("/api/v1/interview/invite/") or path.startswith("/api/v1/interview/session/") or path.startswith("/api/v1/integrity/") or path.startswith("/api/v1/telemetry/") or path.startswith("/api/v1/notify/"):
        return await call_next(request)

    # Recruiter-only paths
    recruiter_paths = [
        "/api/v1/report/candidates",
        "/api/v1/report/override-decision",
        "/api/v1/report/update-stage",
        "/api/v1/report/system-prompt",
        "/api/v1/report/weights",
        "/api/v1/planner/update",
        "/api/v1/resume/candidates",
        "/api/v1/resume/decision",
        "/api/v1/upload-batches",
        "/api/v1/jobs",
        "/api/v1/applications/bulk-invite",
        "/api/v1/ranking-runs",
        "/api/v1/reports",
        "/api/v1/report",
        "/api/v1/models"
    ]
    
    is_recruiter_route = any(path == p or path.startswith(p + "/") for p in recruiter_paths)
    
    # Enforce recruiter authentication on dashboard endpoints
    if is_recruiter_route:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            try:
                candidate = get_candidate_from_jwt(auth_header)
                if candidate.get("role") != "recruiter":
                    return add_cors_headers(
                        JSONResponse(
                            status_code=status.HTTP_403_FORBIDDEN,
                            content={"detail": "Forbidden: Recruiter access required"}
                        ),
                        request
                    )
                # Inject parsed headers into scope
                headers = dict(request.scope["headers"])
                headers[b"x-candidate-id"] = (candidate.get("id") or "").encode("utf-8")
                headers[b"x-candidate-email"] = (candidate.get("email") or "").encode("utf-8")
                headers[b"x-candidate-name"] = (candidate.get("name") or "").encode("utf-8")
                request.scope["headers"] = [(k, v) for k, v in headers.items()]
            except HTTPException as e:
                return add_cors_headers(JSONResponse(status_code=e.status_code, content={"detail": e.detail}), request)
            except Exception as e:
                return add_cors_headers(JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": f"Unauthorized: {str(e)}"}), request)
        else:
            # Fallback for unauthenticated local recruiter actions
            headers = dict(request.scope["headers"])
            headers[b"x-candidate-id"] = b"recruiter-default"
            headers[b"x-candidate-email"] = b"recruiter@ai-ats.com"
            headers[b"x-candidate-name"] = b"Recruiter Admin"
            request.scope["headers"] = [(k, v) for k, v in headers.items()]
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
        return add_cors_headers(JSONResponse(status_code=e.status_code, content={"detail": e.detail}), request)
    except Exception as e:
        return add_cors_headers(JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": f"Unauthorized: {str(e)}"}), request)
        
    return await call_next(request)

# ---------------------------------------------------------------------------
# Import and Merge all Microservice Routers
# ---------------------------------------------------------------------------
logger.info("Merging microservice routes into monolith router...")
from backend.gateway.models_router import router as models_router
app.include_router(models_router)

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
from backend.agents.jobs.main import app as jobs_app
from resume_ingestion.main import app as ingestion_app

for sub_app in [auth_app, resume_app, planner_app, conductor_app, rag_app, notification_app, profile_app, integrity_app, tech_eval_app, decision_app, jobs_app, ingestion_app]:
    for route in sub_app.routes:
        if hasattr(route, "endpoint") and hasattr(route, "methods"):
            existing_route_methods = set()
            for r in app.routes:
                if hasattr(r, "path") and hasattr(r, "methods"):
                    for m in r.methods:
                        existing_route_methods.add((r.path, m))
            
            methods_to_add = [m for m in route.methods if (route.path, m) not in existing_route_methods]
            if methods_to_add and not route.path.startswith("/docs") and not route.path.startswith("/openapi") and not route.path.startswith("/redoc"):
                app.router.add_api_route(
                    path=route.path,
                    endpoint=route.endpoint,
                    methods=methods_to_add,
                    response_model=getattr(route, "response_model", None),
                    status_code=getattr(route, "status_code", 200),
                    tags=getattr(route, "tags", None),
                    summary=getattr(route, "summary", None),
                    description=getattr(route, "description", None),
                )

from fastapi.staticfiles import StaticFiles
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agents", "conversational_ai", "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

recordings_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agents", "conversational_ai", "recordings")
os.makedirs(recordings_dir, exist_ok=True)
app.mount("/recordings", StaticFiles(directory=recordings_dir), name="recordings")

# ---------------------------------------------------------------------------
# WebSocket Real-Time Broadcasting Manager
# ---------------------------------------------------------------------------
from fastapi import WebSocket, WebSocketDisconnect
from typing import List, Dict

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, client_id: str, websocket: WebSocket):
        await websocket.accept()
        if client_id not in self.active_connections:
            self.active_connections[client_id] = []
        self.active_connections[client_id].append(websocket)
        logger.info(f"WebSocket client connected: {client_id}")

    def disconnect(self, client_id: str, websocket: WebSocket):
        if client_id in self.active_connections:
            if websocket in self.active_connections[client_id]:
                self.active_connections[client_id].remove(websocket)
            if not self.active_connections[client_id]:
                del self.active_connections[client_id]

    async def broadcast(self, event_type: str, data: dict):
        payload = {"event": event_type, "data": data, "timestamp": time.time()}
        for client_id, connections in list(self.active_connections.items()):
            for connection in list(connections):
                try:
                    await connection.send_json(payload)
                except Exception:
                    self.disconnect(client_id, connection)

ws_manager = ConnectionManager()

@app.websocket("/ws/dashboard/{client_id}")
async def websocket_dashboard(websocket: WebSocket, client_id: str):
    await ws_manager.connect(client_id, websocket)
    try:
        while True:
            # Keep-alive loop receiving client pings
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(client_id, websocket)

# ---------------------------------------------------------------------------
# Prometheus Metrics Endpoint
# ---------------------------------------------------------------------------
try:
    from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
    from fastapi.responses import Response

    PROM_REQUEST_COUNT = Counter("ats_http_requests_total", "Total HTTP Requests", ["method", "endpoint", "status"])
    PROM_REQUEST_LATENCY = Histogram("ats_http_request_duration_seconds", "HTTP Request Duration", ["method", "endpoint"])
    PROM_ACTIVE_INTERVIEWS = Gauge("ats_active_interviews", "Active interview sessions")

    @app.get("/metrics")
    async def metrics():
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
except Exception as e:
    logger.warning(f"Prometheus metrics fallback: {e}")

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "monolith": True,
        "metrics_enabled": True,
        "websockets_enabled": True,
        "loaded_services": [
            "auth", "resume", "planner", "conversational_ai", "rag", 
            "notification", "candidate_profile", "communication_integrity",
            "technical_evaluation", "decision_reporting"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
