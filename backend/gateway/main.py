import sys
import os
import logging
import asyncio
from fastapi import FastAPI, Request, Response, HTTPException, status, WebSocket
from fastapi.middleware.cors import CORSMiddleware
import httpx
import jwt
import websockets as ws_lib

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from backend.shared.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api_gateway")

app = FastAPI(title="API Gateway")

# Enable Cross-Origin Resource Sharing (CORS) for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared HTTP client for reverse-proxy forwarding
http_client = httpx.AsyncClient()

# Define routing targets (can be overridden in environment variables)
SERVICES = {
    "auth": os.getenv("AUTH_SERVICE_URL", "http://localhost:8010"),
    "resume": os.getenv("RESUME_SERVICE_URL", "http://localhost:8015"),
    "orchestrator": os.getenv("ORCHESTRATOR_SERVICE_URL", "http://localhost:8020"),
    "profile": os.getenv("PROFILE_SERVICE_URL", "http://localhost:8030"),
    "planner": os.getenv("PLANNER_SERVICE_URL", "http://localhost:8050"),
    "integrity": os.getenv("INTEGRITY_SERVICE_URL", "http://localhost:8075")
}

# Response headers we must NOT copy back verbatim (they describe the raw
# upstream body; Starlette re-computes them and mismatches break clients)
_SKIP_RESPONSE_HEADERS = {"content-length", "transfer-encoding", "content-encoding", "connection"}

# ---------------------------------------------------------------------------
# Day 5: Rate limiting (Redis fixed-window counter, in-memory fallback).
# Protects login brute-forcing and runaway frontend loops at the front door.
# ---------------------------------------------------------------------------
RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "120"))   # per window
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

try:
    import redis as redis_lib
    _redis = redis_lib.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
    _redis.ping()
    logger.info("Rate limiter using Redis")
except Exception:
    _redis = None
    logger.warning("Redis unavailable — rate limiter using in-memory fallback")

_memory_buckets: dict = {}  # {key: (window_start_ts, count)} — fallback only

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
            pass  # Redis died mid-flight — fall through to memory
    now = time.time()
    window_start, count = _memory_buckets.get(client_key, (now, 0))
    if now - window_start > RATE_LIMIT_WINDOW:
        window_start, count = now, 0
    count += 1
    _memory_buckets[client_key] = (window_start, count)
    return count > RATE_LIMIT_MAX

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if _is_rate_limited(client_ip):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            {"detail": "Too many requests — slow down"},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"Retry-After": str(RATE_LIMIT_WINDOW)},
        )
    return await call_next(request)

def get_candidate_from_jwt(auth_header: str) -> dict:
    """
    Decodes the Bearer JWT token from the Authorization header
    and returns the candidate's claims.
    """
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
            "name": payload.get("name") or "Candidate"
        }
    except jwt.PyJWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token verification failed: {str(e)}"
        )

@app.api_route("/api/v1/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_auth(request: Request, path: str):
    """
    Routes all authentication requests directly to the Auth Agent (Sherwin).
    No JWT check required for login/signup.
    """
    target_url = f"{SERVICES['auth']}/api/v1/auth/{path}"
    return await proxy_request(request, target_url)

@app.api_route("/api/v1/interview/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_interview(request: Request, path: str):
    """
    Routes active interview session requests to the LangGraph Orchestrator.
    Requires JWT validation.
    """
    auth_header = request.headers.get("Authorization")
    candidate = get_candidate_from_jwt(auth_header)
    
    # Inject decoded candidate credentials into headers for downstream microservices
    custom_headers = {
        "X-Candidate-ID": candidate["id"],
        "X-Candidate-Email": candidate["email"],
        "X-Candidate-Name": candidate["name"]
    }
    
    target_url = f"{SERVICES['orchestrator']}/api/v1/interview/{path}"
    return await proxy_request(request, target_url, custom_headers)

@app.api_route("/api/v1/resume/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_resume(request: Request, path: str):
    """
    Routes resume upload/screening requests to Sabareesh's Resume Screening Agent.
    Requires JWT validation.
    """
    auth_header = request.headers.get("Authorization")
    candidate = get_candidate_from_jwt(auth_header)

    custom_headers = {
        "X-Candidate-ID": candidate["id"],
        "X-Candidate-Email": candidate["email"],
        "X-Candidate-Name": candidate["name"]
    }

    target_url = f"{SERVICES['resume']}/api/v1/resume/{path}"
    return await proxy_request(request, target_url, custom_headers)

@app.api_route("/api/v1/profile/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_profile(request: Request, path: str):
    """
    Routes candidate profile requests to Monish P's Candidate Profile Agent.
    Requires JWT validation.
    """
    auth_header = request.headers.get("Authorization")
    candidate = get_candidate_from_jwt(auth_header)

    custom_headers = {
        "X-Candidate-ID": candidate["id"],
        "X-Candidate-Email": candidate["email"],
        "X-Candidate-Name": candidate["name"]
    }

    target_url = f"{SERVICES['profile']}/api/v1/profile/{path}"
    return await proxy_request(request, target_url, custom_headers)

@app.api_route("/api/v1/planner/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_planner(request: Request, path: str):
    """
    Routes interview planner requests to Monish P's Interview Planner Agent.
    Requires JWT validation.
    """
    auth_header = request.headers.get("Authorization")
    candidate = get_candidate_from_jwt(auth_header)

    custom_headers = {
        "X-Candidate-ID": candidate["id"],
        "X-Candidate-Email": candidate["email"],
        "X-Candidate-Name": candidate["name"]
    }

    target_url = f"{SERVICES['planner']}/api/v1/planner/{path}"
    return await proxy_request(request, target_url, custom_headers)

@app.get("/health")
async def health():
    """
    Pings every downstream service — a live status board of whose agent is up.
    """
    async def check(name: str, base_url: str):
        try:
            r = await http_client.get(f"{base_url}/health", timeout=2.0)
            return name, ("up" if r.status_code == 200 else f"error {r.status_code}")
        except Exception:
            return name, "down"

    results = await asyncio.gather(*(check(n, u) for n, u in SERVICES.items()))
    return {"gateway": "ok", "services": dict(results)}

@app.api_route("/api/v1/integrity/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def route_integrity(request: Request, path: str):
    """
    Routes active interview session telemetry to the Communication & Integrity Agent.
    Requires JWT validation.
    """
    auth_header = request.headers.get("Authorization")
    candidate = get_candidate_from_jwt(auth_header)
    
    # Inject candidate details into headers for the integrity service if needed
    custom_headers = {
        "X-Candidate-ID": candidate["id"],
        "X-Candidate-Email": candidate["email"]
    }
    
    target_url = f"{SERVICES['integrity']}/api/v1/integrity/{path}"
    return await proxy_request(request, target_url, custom_headers)

@app.websocket("/api/v1/integrity/telemetry/ws/{session_id}")
async def route_telemetry_websocket(websocket: WebSocket, session_id: str):
    """
    WebSocket proxy route to forward telemetry websocket streams from frontend browser client
    downstream to the Communication & Integrity Agent.
    """
    await websocket.accept()
    # Establish a connection to the downstream integrity service websocket
    downstream_ws_url = SERVICES["integrity"].replace("http://", "ws://").replace("https://", "wss://")
    target_ws_url = f"{downstream_ws_url}/api/v1/integrity/telemetry/ws/{session_id}"
    logger.info(f"Establishing proxy WebSocket connection to: {target_ws_url}")
    
    try:
        async with ws_lib.connect(target_ws_url) as downstream_ws:
            async def forward_to_downstream():
                try:
                    while True:
                        msg = await websocket.receive_text()
                        await downstream_ws.send(msg)
                except Exception:
                    pass
                    
            async def forward_to_client():
                try:
                    while True:
                        msg = await downstream_ws.recv()
                        await websocket.send_text(msg)
                except Exception:
                    pass
                    
            await asyncio.gather(forward_to_downstream(), forward_to_client())
    except Exception as e:
        logger.error(f"WebSocket gateway proxy failed: {e}")
    finally:
        try:
            await websocket.close()
        except Exception:
            pass

async def proxy_request(request: Request, target_url: str, custom_headers: dict = None) -> Response:
    """
    Helper function to copy incoming requests and proxy them to downstream services.
    """
    body = await request.body()
    headers = dict(request.headers)
    
    # Remove Host header to avoid routing loops
    headers.pop("host", None)
    
    # Inject custom headers if provided
    if custom_headers:
        headers.update(custom_headers)

    try:
        response = await http_client.request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body,
            params=request.query_params,
            timeout=30.0
        )
        response_headers = {
            k: v for k, v in response.headers.items()
            if k.lower() not in _SKIP_RESPONSE_HEADERS
        }
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=response_headers,
            media_type=response.headers.get("content-type")
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gateway routing failed: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
