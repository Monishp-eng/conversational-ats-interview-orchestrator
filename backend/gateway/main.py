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
    "orchestrator": os.getenv("ORCHESTRATOR_SERVICE_URL", "http://localhost:8020"),
    "profile": os.getenv("PROFILE_SERVICE_URL", "http://localhost:8030"),
    "planner": os.getenv("PLANNER_SERVICE_URL", "http://localhost:8050"),
    "integrity": os.getenv("INTEGRITY_SERVICE_URL", "http://localhost:8075")
}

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
            "name": payload.get("name")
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
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gateway routing failed: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
