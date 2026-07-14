"""
End-to-end test for Siddharth's components: API Gateway (8000) + Orchestrator (8020).

Run both services first (from repo root, two terminals):
    python backend/orchestrator/main.py
    python backend/gateway/main.py

Then:  python tests/test_siddharth_gateway_orchestrator.py

All other agents may be OFFLINE — orchestrator nodes fall back to simulations.
"""
import datetime as dt
import os
import sys
import uuid

import httpx
import jwt

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.shared.config import settings

GW = "http://localhost:8000"
SESSION_ID = str(uuid.uuid4())  # fresh session every run


def make_token() -> str:
    now = dt.datetime.now(dt.timezone.utc)
    return jwt.encode(
        {"sub": "cand-e2e", "email": "test@example.com", "name": "Test Candidate",
         "exp": now + dt.timedelta(minutes=30)},
        settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM,
    )


def main() -> None:
    headers = {"Authorization": f"Bearer {make_token()}"}

    # 1. Gateway rejects missing/invalid JWT
    assert httpx.post(f"{GW}/api/v1/interview/start", json={}).status_code == 401
    assert httpx.post(f"{GW}/api/v1/interview/start", json={},
                      headers={"Authorization": "Bearer garbage"}).status_code == 401
    print("1. gateway rejects missing/bad JWT")

    # 2. Health board
    health = httpx.get(f"{GW}/health", timeout=15).json()
    print(f"2. health board: {health['services']}")

    # 3. Start interview (screen -> profile -> plan, pauses before first turn)
    r = httpx.post(f"{GW}/api/v1/interview/start",
                   json={"candidate_id": "cand-e2e", "session_id": SESSION_ID},
                   headers=headers, timeout=90)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "planning_completed", data
    steps = data["steps"]
    print(f"3. interview started, plan: {steps}")

    # 4. Converse through every plan step
    turn, done = 0, False
    while not done and turn < 10:
        turn += 1
        r = httpx.post(f"{GW}/api/v1/interview/converse",
                       json={"session_id": SESSION_ID, "candidate_id": "cand-e2e",
                             "transcript": f"my answer for turn {turn}"},
                       headers=headers, timeout=90)
        assert r.status_code == 200, r.text
        data = r.json()
        done = data["is_completed"]
        print(f"   turn {turn}: step={data['current_step']} completed={done}")
    assert done, "interview never completed"
    assert turn == len(steps), f"expected {len(steps)} turns, took {turn}"
    print(f"4. completed in exactly {turn} turns")

    # 5. Unknown session -> 404
    assert httpx.post(f"{GW}/api/v1/interview/converse",
                      json={"session_id": "ghost", "candidate_id": "x", "transcript": "hi"},
                      headers=headers, timeout=30).status_code == 404
    print("5. unknown session -> 404")

    print("\nALL CHECKS PASSED — Siddharth's components are working")


if __name__ == "__main__":
    main()
