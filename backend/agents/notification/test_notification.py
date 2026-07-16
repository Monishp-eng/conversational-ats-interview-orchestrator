import sys
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add the project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from backend.agents.notification.main import app, get_db
from backend.shared.models.db_models import Base, EmailLog

# 1. Setup temporary file-based SQLite database for unit tests
TEST_DB_FILE = "test_temp.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create all database tables in sqlite
Base.metadata.create_all(bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

# Override the FastAPI Dependency
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(scope="session", autouse=True)
def cleanup(request):
    """
    Session-level fixture to cleanup the temporary SQLite file database.
    """
    def remove_test_db():
        engine.dispose()
        if os.path.exists(TEST_DB_FILE):
            try:
                os.remove(TEST_DB_FILE)
            except Exception as e:
                print(f"Error cleaning up test DB file: {e}")
    request.addfinalizer(remove_test_db)

def test_send_candidate_invitation_success():
    """
    Test sending a candidate invitation email.
    """
    payload = {
        "recipient_email": "candidate@example.com",
        "subject": "AI Interview Invitation - Software Engineer",
        "template_name": "candidate_invitation",
        "template_data": {
            "candidate_name": "Sivabalaji",
            "position": "Software Engineer",
            "company_name": "Antigravity Corp",
            "interview_link": "https://example.com/interview/session123"
        },
        "session_id": "session-uuid-123"
    }
    
    response = client.post("/api/v1/notify/email", json=payload)
    print("RESPONSE STATUS:", response.status_code)
    print("RESPONSE BODY:", response.text)
    assert response.status_code == 200
    
    json_response = response.json()
    assert json_response["status"] == "queued"
    assert "delivery_id" in json_response
    
    # Verify it was logged in the database
    db = TestingSessionLocal()
    email_log = db.query(EmailLog).filter(EmailLog.id == json_response["delivery_id"]).first()
    assert email_log is not None
    assert email_log.recipient_email == "candidate@example.com"
    assert email_log.subject == "AI Interview Invitation - Software Engineer"
    assert email_log.template_name == "candidate_invitation"
    assert email_log.session_id == "session-uuid-123"
    db.close()

def test_send_recruiter_scorecard_success():
    """
    Test sending a recruiter scorecard email.
    """
    payload = {
        "recipient_email": "recruiter@example.com",
        "subject": "Interview Evaluation Scorecard: Sivabalaji",
        "template_name": "recruiter_scorecard",
        "template_data": {
            "candidate_name": "Sivabalaji",
            "position": "Python Developer",
            "overall_score": 88.5,
            "scores": {
                "resume_score": 90.0,
                "technical_score": 85.0,
                "communication_score": 92.0,
                "integrity_score": 95.0
            },
            "final_decision": "Strong Hire",
            "summary": "Excellent technical proficiency in FastAPI and database schemas. Strong soft skills.",
            "report_url": "https://example.com/reports/sivabalaji"
        },
        "session_id": "session-uuid-456"
    }
    
    response = client.post("/api/v1/notify/email", json=payload)
    assert response.status_code == 200
    
    json_response = response.json()
    assert json_response["status"] == "queued"
    
    # Verify it was logged in the database
    db = TestingSessionLocal()
    email_log = db.query(EmailLog).filter(EmailLog.id == json_response["delivery_id"]).first()
    assert email_log is not None
    assert email_log.recipient_email == "recruiter@example.com"
    assert email_log.template_name == "recruiter_scorecard"
    assert email_log.session_id == "session-uuid-456"
    db.close()

def test_send_fallback_template_success():
    """
    Test sending an email using a non-existent template falls back to default layout.
    """
    payload = {
        "recipient_email": "user@example.com",
        "subject": "Generic Notification",
        "template_name": "non_existent_template",
        "template_data": {
            "header": "System Alert",
            "details": "This is a generic details message."
        }
    }
    
    response = client.post("/api/v1/notify/email", json=payload)
    assert response.status_code == 200
    
    json_response = response.json()
    assert json_response["status"] == "queued"
    
    # Verify it was logged in the database
    db = TestingSessionLocal()
    email_log = db.query(EmailLog).filter(EmailLog.id == json_response["delivery_id"]).first()
    assert email_log is not None
    assert email_log.recipient_email == "user@example.com"
    assert email_log.template_name == "non_existent_template"
    db.close()

if __name__ == "__main__":
    import sys
    pytest.main(sys.argv)
