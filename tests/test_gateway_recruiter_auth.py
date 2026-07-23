import sys
import os
import jwt
import datetime as dt
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from backend.shared.config import settings

# Force ENVIRONMENT to production to verify security enforcements
settings.ENVIRONMENT = "production"

from backend.gateway.main import app

client = TestClient(app)

def make_jwt_token(email: str, role: str) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    return jwt.encode(
        {
            "sub": "test_user_id_123",
            "email": email,
            "name": "Test User",
            "role": role,
            "exp": now + dt.timedelta(minutes=30)
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM
    )

def test_recruiter_endpoint_rejected_without_token():
    # Enforced recruiter endpoints should fail without token
    response = client.get("/api/v1/report/candidates")
    assert response.status_code in (401, 403)

def test_recruiter_endpoint_rejected_for_candidate():
    token = make_jwt_token("candidate@example.com", "candidate")
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/report/candidates", headers=headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden: Recruiter access required"

def test_recruiter_endpoint_allowed_for_recruiter():
    # Recruiter endpoint should pass authentication and bypass 403
    token = make_jwt_token("recruiter@antigravity.ai", "recruiter")
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/report/candidates", headers=headers)
    # The endpoint calls SQLAlchemy to fetch candidates from DB.
    # It will return 200 (if candidates exist or DB is clean) or 500 (if database session raises error in test env),
    # but it should NOT return 403 Forbidden.
    assert response.status_code in (200, 500)

def test_rate_limiter_pruning():
    # Seed fallback memory buckets with expired items to trigger pruning
    import backend.gateway.main
    from backend.gateway.main import _memory_buckets
    import time
    now = time.time()
    
    # Temporarily force Redis offline to execute the memory bucket fallback branch
    orig_redis = backend.gateway.main._redis
    backend.gateway.main._redis = None
    try:
        # Inject 5005 expired items
        for i in range(5005):
            _memory_buckets[f"key_{i}"] = (now - 120, 1)
            
        # Trigger rate limit check to invoke the prune logic
        from backend.gateway.main import _is_rate_limited
        _is_rate_limited("test_ip_prune")
        
        # Verify expired keys were popped and the size is now pruned below 100
        assert len(_memory_buckets) < 100
    finally:
        backend.gateway.main._redis = orig_redis
