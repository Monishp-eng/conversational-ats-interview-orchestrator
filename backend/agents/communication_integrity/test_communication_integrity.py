import sys
import os
import uuid
from datetime import datetime
import logging
from fastapi.testclient import TestClient

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from backend.agents.communication_integrity.main import app
from backend.shared.database.connection import SessionLocal
from backend.shared.models.db_models import TelemetryEvent, EvaluationResult, InterviewSession, Candidate

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_communication_integrity")

client = TestClient(app)

def run_tests():
    print("=" * 60)
    print("RUNNING COMMUNILITY & INTEGRITY AGENT TESTS")
    print("=" * 60)
    
    passed_all = True
    db = SessionLocal()
    
    # 1. Setup a test candidate and session in database to support FK constraints
    print("\nSetting up test session in database...")
    candidate_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    try:
        # Create test candidate
        candidate = Candidate(
            id=candidate_id,
            email=f"test_integrity_{candidate_id[:8]}@example.com",
            password_hash="hashed_password",
            full_name="Integrity Test Candidate"
        )
        db.add(candidate)
        db.commit()
        
        # Create test session
        session = InterviewSession(
            id=session_id,
            candidate_id=candidate_id,
            status="Active"
        )
        db.add(session)
        db.commit()
        print(f"   Test Session {session_id} successfully created.")
    except Exception as e:
        print(f"   DB Setup failed: {e}")
        passed_all = False
        db.close()
        return

    # 2. Test POST /api/v1/integrity/telemetry
    print("\nTest 1: POST /api/v1/integrity/telemetry...")
    payload = {
        "session_id": session_id,
        "event_type": "tab_switch",
        "timestamp": datetime.utcnow().isoformat(),
        "duration_seconds": 8
    }
    try:
        response = client.post("/api/v1/integrity/telemetry", json=payload)
        if response.status_code == 200:
            data = response.json()
            print("   Telemetry Post Success!")
            print(f"      Status: {data['status']}")
            print(f"      Integrity Violations: {data['integrity_violations_count']}")
            if data['integrity_violations_count'] != 1:
                print("      Expected violations count to be 1.")
                passed_all = False
        else:
            print(f"   Telemetry Post Failed: {response.status_code} - {response.text}")
            passed_all = False
    except Exception as e:
        print(f"   Error during telemetry post: {e}")
        passed_all = False

    # 3. Test WebSocket Telemetry connection
    print("\nTest 2: WebSocket /api/v1/integrity/telemetry/ws/{session_id}...")
    try:
        with client.websocket_connect(f"/api/v1/integrity/telemetry/ws/{session_id}") as websocket:
            # Send window blur event
            websocket.send_json({
                "event_type": "blur",
                "timestamp": datetime.utcnow().isoformat(),
                "duration_seconds": 0
            })
            # Receive response
            ws_response = websocket.receive_json()
            print("   WebSocket Ingestion Success!")
            print(f"      Status: {ws_response['status']}")
            print(f"      Event: {ws_response['event_type']}")
            print(f"      Violations: {ws_response['violations_count']}")
            if ws_response['violations_count'] != 2: # 1 tab_switch from Test 1 + 1 blur
                print(f"      Expected violations count to be 2, got {ws_response['violations_count']}.")
                passed_all = False
    except Exception as e:
        print(f"   WebSocket Ingestion Failed: {e}")
        passed_all = False

    # 4. Test POST /api/v1/eval/soft-skills
    print("\nTest 3: POST /api/v1/eval/soft-skills...")
    eval_payload = {
        "session_id": session_id,
        "transcript": "Um, so... I think that, like, FastAPI is very fast because of async...",
        "telemetry_events": []
    }
    try:
        response = client.post("/api/v1/eval/soft-skills", json=eval_payload)
        if response.status_code == 200:
            data = response.json()
            print("   Soft Skills Evaluation Success!")
            print(f"      Communication Score: {data['communication_score']}")
            print(f"      Communication Feedback: {data['communication_feedback']}")
            print(f"      Integrity Score: {data['integrity_score']}")
            print(f"      Integrity Flags: {data['integrity_flags']}")
            print(f"      Flagged for review: {data['is_flagged_for_review']}")
            
            # Expected integrity score: 100 - (1 tab_switch * 10) - (1 blur * 5) = 85
            if data['integrity_score'] != 85.0:
                print(f"      Expected integrity score 85.0, got {data['integrity_score']}.")
                passed_all = False
        else:
            print(f"   Soft Skills Evaluation Failed: {response.status_code} - {response.text}")
            passed_all = False
    except Exception as e:
        print(f"   Error during soft skills evaluation: {e}")
        passed_all = False

    # 5. Verify database records
    print("\nTest 4: Verifying SQL Database persistence...")
    try:
        events = db.query(TelemetryEvent).filter(TelemetryEvent.session_id == session_id).all()
        print(f"   Database Row count -> Telemetry events: {len(events)}")
        if len(events) != 2:
            print(f"     Expected 2 events in database, found {len(events)}")
            passed_all = False
            
        eval_res = db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).first()
        if eval_res:
            print(f"   Database Row -> Evaluation Results:")
            print(f"      - Comm score: {eval_res.communication_score}")
            print(f"      - Integrity score: {eval_res.integrity_score}")
            print(f"      - Overall score: {eval_res.overall_score}")
        else:
            print("     Expected EvaluationResult record in database, but none was found.")
            passed_all = False
    except Exception as e:
        print(f"   Database verification queries failed: {e}")
        passed_all = False
    finally:
        # Clean up database
        print("\nCleaning up database test records...")
        try:
            db.query(EvaluationResult).filter(EvaluationResult.session_id == session_id).delete()
            db.query(TelemetryEvent).filter(TelemetryEvent.session_id == session_id).delete()
            db.query(InterviewSession).filter(InterviewSession.id == session_id).delete()
            db.query(Candidate).filter(Candidate.id == candidate_id).delete()
            db.commit()
            print("   Cleaned successfully.")
        except Exception as cleanup_err:
            db.rollback()
            print(f"   Cleanup error: {cleanup_err}")
        db.close()
        
    print("\n" + "=" * 60)
    if passed_all:
        print("ALL INTEGRITY AGENT TESTS PASSED SUCCESSFULLY!")
    else:
        print("SOME INTEGRITY AGENT TESTS FAILED.")
    print("=" * 60)
    
    # Exit with code if failed
    if not passed_all:
         sys.exit(1)

if __name__ == "__main__":
    run_tests()
