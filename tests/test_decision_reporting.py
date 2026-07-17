import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from backend.agents.decision_reporting.main import app

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "decision_reporting"}

def test_generate_report_fallback_payload():
    payload = {
        "session_id": "test_session_123",
        "candidate_id": "test_candidate_123",
        "evaluations": {
            "resume_score": 80.0,
            "technical_score": 90.0,
            "communication_score": 85.0,
            "integrity_score": 95.0,
            "is_flagged_for_review": False
        }
    }
    # Expected weighted score:
    # 80 * 0.15 + 90 * 0.35 + 85 * 0.25 + 95 * 0.25
    # = 12.0 + 31.5 + 21.25 + 23.75 = 88.5
    # Decision for score >= 85 should be "Strong Hire"
    
    response = client.post("/api/v1/report/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "Strong Hire"
    assert data["overall_score"] == 88.5
    assert "test_session_123" in data["report_url"]
    assert data["score_breakdown"]["resume_ats_score"] == 80.0
    assert data["score_breakdown"]["technical_score"] == 90.0
    assert data["score_breakdown"]["communication_score"] == 85.0
    assert data["score_breakdown"]["integrity_score"] == 95.0
    assert isinstance(data["summary"], str) and len(data["summary"]) > 0

def test_generate_report_flagged_rejection():
    payload = {
        "session_id": "test_session_flagged",
        "candidate_id": "test_candidate_flagged",
        "evaluations": {
            "ats_score": 90.0,
            "technical_score": 90.0,
            "communication_score": 90.0,
            "integrity_score": 50.0,  # Below 60 threshold
            "is_flagged_for_review": True
        }
    }
    response = client.post("/api/v1/report/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "Reject"
    assert isinstance(data["summary"], str) and len(data["summary"]) > 0

def test_get_session_report_not_found():
    response = client.get("/api/v1/report/non_existent_session_abc")
    assert response.status_code == 404

def test_weights_endpoint():
    # 1. GET weights (should return defaults initially)
    response = client.get("/api/v1/report/weights")
    assert response.status_code == 200
    data = response.json()
    assert data["resume"] == 0.15
    assert data["technical"] == 0.35
    assert data["communication"] == 0.25
    assert data["integrity"] == 0.25

    # 2. POST custom weights
    payload = {
        "resume": 0.20,
        "technical": 0.40,
        "communication": 0.20,
        "integrity": 0.20
    }
    response = client.post("/api/v1/report/weights", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["resume"] == 0.20
    assert data["technical"] == 0.40

    # 3. GET weights again to confirm change
    response = client.get("/api/v1/report/weights")
    assert response.status_code == 200
    data = response.json()
    assert data["technical"] == 0.40

    # 4. Clean up / reset to default
    default_payload = {
        "resume": 0.15,
        "technical": 0.35,
        "communication": 0.25,
        "integrity": 0.25
    }
    client.post("/api/v1/report/weights", json=default_payload)


def test_override_decision():
    # 1. Setup a candidate session report
    payload = {
        "session_id": "test_session_override_123",
        "candidate_id": "test_candidate_123",
        "evaluations": {
            "resume_score": 80.0,
            "technical_score": 90.0,
            "communication_score": 85.0,
            "integrity_score": 95.0,
            "is_flagged_for_review": False
        }
    }
    response = client.post("/api/v1/report/generate", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "Strong Hire"

    # 2. Call override endpoint to change decision to Reject
    override_payload = {
        "session_id": "test_session_override_123",
        "decision": "Reject"
    }
    response = client.post("/api/v1/report/override-decision", json=override_payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["decision"] == "Reject"

    # 3. GET session report and verify the decision was updated
    response = client.get("/api/v1/report/test_session_override_123")
    assert response.status_code == 200
    assert response.json()["decision"] == "Reject"
    assert response.json()["report_json"]["decision"] == "Reject"


