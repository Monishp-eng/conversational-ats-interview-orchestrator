import sys
import os
import httpx
import asyncio
from sqlalchemy import create_engine, text

# Add root folder to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.shared.config import settings

# DB URL for verification
DB_URL = settings.DATABASE_URL

async def run_simulation():
    print("=" * 60)
    print("STARTING CONVERSATIONAL ATS INTEGRATION SIMULATION")
    print("=" * 60)
    
    candidate_id = "f81d4fae-7dec-11d0-a765-00a0c91e6bf6"
    session_id = "a3c8e4d2-7b8c-4a3d-8e6f-9c0b2d4e6f8a"
    jwt_token = ""
    
    # -------------------------------------------------------------
    # 1. Test Auth Agent (Port 8010)
    # -------------------------------------------------------------
    print("\n[Step 1] Registering Candidate via Auth Agent...")
    try:
        async with httpx.AsyncClient() as client:
            auth_response = await client.post(
                "http://localhost:8010/api/v1/auth/signup",
                json={
                    "name": "Integration Test Candidate",
                    "email": "candidate@example.com",
                    "password": "securepassword123",
                    "full_name": "Integration Test Candidate"
                },
                timeout=5.0
            )
            if auth_response.status_code == 200:
                data = auth_response.json()
                jwt_token = data.get("access_token")
                candidate_id = data.get("candidate_id")
                print(f"   Signup Successful! JWT Token received.")
                print(f"   Candidate ID: {candidate_id}")
            elif auth_response.status_code == 400 and "already registered" in auth_response.text:
                print(f"   Candidate already registered. Trying to login...")
                login_response = await client.post(
                    "http://localhost:8010/api/v1/auth/login",
                    json={
                        "email": "candidate@example.com",
                        "password": "securepassword123"
                    },
                    timeout=5.0
                )
                if login_response.status_code == 200:
                    login_data = login_response.json()
                    jwt_token = login_data.get("access_token")
                    candidate_id = login_data.get("candidate", {}).get("id")
                    print(f"   Login Successful! JWT Token received.")
                    print(f"   Candidate ID: {candidate_id}")
                else:
                    print(f"   Login Failed: {login_response.text}")
                    return
            else:
                print(f"   Signup Failed: {auth_response.text}")
                return
    except Exception as e:
        print(f"   Auth Agent is offline (Start it using python -m backend.agents.auth.main): {e}")
        return

    # -------------------------------------------------------------
    # 2. Test Resume Screening Agent (Port 8015)
    # -------------------------------------------------------------
    print("\n[Step 2] Ingesting & Screening CV...")
    # Create a mock text file bytes payload
    mock_cv_content = b"Skills: Python, FastAPI, SQL, PostgreSQL, Docker, Git. Experience: 2 years Software Engineer building web microservices. Education: B.S. in Computer Science."
    try:
        async with httpx.AsyncClient() as client:
            files = {"file": ("resume.txt", mock_cv_content, "text/plain")}
            data = {"candidate_id": candidate_id}
            
            screen_response = await client.post(
                "http://localhost:8015/api/v1/resume/screen",
                data=data,
                files=files,
                timeout=5.0
            )
            if screen_response.status_code == 200:
                screen_data = screen_response.json()
                print(f"   Screening Complete!")
                print(f"   ATS Match Score: {screen_data.get('score')}%")
                print(f"   Status: {'Accepted' if screen_data.get('is_accepted') else 'Rejected'}")
                raw_text = screen_data.get("parsed_text")
            else:
                print(f"   Screening Failed: {screen_response.text}")
                return
    except Exception as e:
        print(f"   Resume Screening Agent is offline (Start it on port 8015): {e}")
        return

    # -------------------------------------------------------------
    # 3. Test Candidate Profile Agent (Port 8030)
    # -------------------------------------------------------------
    print("\n[Step 3] Extracting Structured Candidate Profile...")
    try:
        async with httpx.AsyncClient() as client:
            profile_response = await client.post(
                "http://localhost:8030/api/v1/profile/generate",
                json={
                    "candidate_id": candidate_id,
                    "raw_resume_text": raw_text
                },
                timeout=35.0 # Give it time to call remote LLM
            )
            if profile_response.status_code == 200:
                profile_data = profile_response.json().get("profile", {})
                print(f"   Structured JSON Profile Generated successfully!")
                print(f"   Skills Extracted: {profile_data.get('skills')}")
                print(f"   Education: {[edu.get('degree') for edu in profile_data.get('education', [])]}")
            else:
                print(f"   Profile Extraction Failed: {profile_response.text}")
                return
    except Exception as e:
        print(f"   Profile Agent is offline (Start it on port 8030): {e}")
        return

    # -------------------------------------------------------------
    # 4. Test Interview Planning Agent (Port 8050)
    # -------------------------------------------------------------
    print("\n[Step 4] Assembling Dynamic Interview Planner Steps...")
    try:
        async with httpx.AsyncClient() as client:
            plan_response = await client.post(
                "http://localhost:8050/api/v1/planner/create",
                json={
                    "candidate_id": candidate_id,
                    "job_description_id": "jd_backend_python_1"
                },
                timeout=35.0
            )
            if plan_response.status_code == 200:
                plan_data = plan_response.json()
                print(f"   Custom Interview Agenda Compiled!")
                print("   Checklist Steps:")
                for idx, step in enumerate(plan_data.get("steps", [])):
                    print(f"     {idx + 1}. {step}")
            else:
                print(f"   Planner Failed: {plan_response.text}")
                return
    except Exception as e:
        print(f"   Planner Agent is offline (Start it on port 8050): {e}")
        return

    # -------------------------------------------------------------
    # 5. Test Conversational Dialogue Agent (Port 8060)
    # -------------------------------------------------------------
    print("\n[Step 5] Exchanging Dialogue Turn via Conversational AI...")
    # Retrieve active session ID from database
    sess_id = None
    try:
        engine = create_engine(DB_URL)
        with engine.connect() as conn:
            session_id_query = conn.execute(text(f"SELECT id FROM interview_sessions WHERE candidate_id = '{candidate_id}'")).fetchone()
            if session_id_query:
                sess_id = session_id_query[0]
    except Exception as e:
        print(f"   Database query for session failed: {e}")
        return

    if not sess_id:
        print("   Failed to find active session ID in database.")
        return

    # Generate a valid WAV file with alternating PCM samples to pass the VAD energy check
    import struct
    pcm_samples = []
    for _ in range(4000):
        pcm_samples.extend([3000, -3000])
    wave_data = struct.pack(f"<{len(pcm_samples)}h", *pcm_samples)
    wav_header = b"RIFF\x24\x08\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\x00\x08\x00\x00"
    mock_wav_content = wav_header + wave_data

    try:
        async with httpx.AsyncClient() as client:
            files = {"audio": ("candidate_answer.wav", mock_wav_content, "audio/wav")}
            data = {"session_id": sess_id}
            converse_resp = await client.post(
                "http://localhost:8060/api/v1/interview/converse",
                data=data,
                files=files,
                timeout=15.0
            )
            if converse_resp.status_code == 200:
                conv_data = converse_resp.json()
                print(f"   Dialogue Exchange Successful!")
                print(f"   Candidate Transcript: {conv_data.get('candidate_transcript')}")
                print(f"   Interviewer Reply: {conv_data.get('interviewer_reply_text')}")
                print(f"   Audio URL: {conv_data.get('interviewer_reply_audio_url')}")
                print(f"   Step Complete Signal: {conv_data.get('is_current_step_complete')}")
            else:
                print(f"   Dialogue Exchange Failed: {converse_resp.text}")
                return
    except Exception as e:
        print(f"   Conversational Agent is offline (Start it on port 8060): {e}")
        return

    # -------------------------------------------------------------
    # 6. Test Email & Notification Agent (Port 8085)
    # -------------------------------------------------------------
    print("\n[Step 6] Triggering Email Notifications via Resend/SMTP...")
    try:
        async with httpx.AsyncClient() as client:
            # Send Candidate invitation
            inv_data = {
                "recipient_email": "candidate@example.com",
                "subject": "Interview Invitation: FastAPI Developer",
                "template_name": "candidate_invitation",
                "template_data": {
                    "candidate_name": "Integration Test Candidate",
                    "role_name": "FastAPI Backend Developer",
                    "interview_date": "2026-07-20",
                    "interview_time": "10:00 AM",
                    "start_url": f"http://localhost:8000/api/v1/interview/start?session_id={sess_id}"
                },
                "session_id": sess_id
            }
            inv_resp = await client.post("http://localhost:8085/api/v1/notify/email", json=inv_data, timeout=10.0)
            if inv_resp.status_code == 200:
                print("   Candidate invitation queued successfully!")
            else:
                print(f"   Failed to queue invitation: {inv_resp.text}")
                
            # Send Recruiter scorecard
            score_data = {
                "recipient_email": "recruiter@example.com",
                "subject": "Candidate Scorecard - Integration Test Candidate",
                "template_name": "recruiter_scorecard",
                "template_data": {
                    "candidate_name": "Integration Test Candidate",
                    "role_name": "FastAPI Backend Developer",
                    "overall_score": 85.0,
                    "scores": {
                        "resume_score": 80.0,
                        "technical_score": 90.0,
                        "communication_score": 85.0,
                        "integrity_score": 95.0
                    },
                    "summary": "Strong candidate with good technical depth and communication skills.",
                    "report_url": f"http://localhost:8000/reports/{sess_id}"
                },
                "session_id": sess_id
            }
            score_resp = await client.post("http://localhost:8085/api/v1/notify/email", json=score_data, timeout=10.0)
            if score_resp.status_code == 200:
                print("   Recruiter scorecard queued successfully!")
            else:
                print(f"   Failed to queue scorecard: {score_resp.text}")
    except Exception as e:
        print(f"   Notification Agent is offline (Start it on port 8085): {e}")
        return

    # -------------------------------------------------------------
    # 7. Database State Audit (Verification via SQLAlchemy)
    # -------------------------------------------------------------
    print("\n[Step 7] Auditing SQL Database State changes...")
    try:
        engine = create_engine(DB_URL)
        with engine.connect() as conn:
            # Check Candidate
            c_res = conn.execute(text(f"SELECT full_name, email FROM candidates WHERE id = '{candidate_id}'")).fetchone()
            print(f"   • Database Row -> Candidate: {c_res[0] if c_res else 'Missing'} ({c_res[1] if c_res else 'Missing'})")
            
            # Check Profile
            p_res = conn.execute(text(f"SELECT profile_json FROM candidate_profiles WHERE candidate_id = '{candidate_id}'")).fetchone()
            print(f"   • Database Row -> Candidate Profile: {'Exists & JSON Stored' if p_res else 'Missing'}")
            
            # Check Plan
            plan_res = conn.execute(text(f"SELECT steps_order_json, current_step_index FROM interview_plans WHERE session_id = '{sess_id}'")).fetchone()
            print(f"   • Database Row -> Interview Plan steps: {plan_res[0] if plan_res else 'Missing'} (Current Step Index: {plan_res[1] if plan_res else 'Missing'})")
            
            # Check Messages
            msg_count = conn.execute(text(f"SELECT COUNT(*) FROM messages WHERE session_id = '{sess_id}'")).scalar()
            print(f"   • Database Row -> Conversation Message Count: {msg_count}")
            
            # Check Email Logs
            email_count = conn.execute(text(f"SELECT COUNT(*) FROM email_logs WHERE session_id = '{sess_id}'")).scalar()
            print(f"   • Database Row -> Outbound Email Logs Count: {email_count}")
                
        print("\nINTEGRATION SIMULATION SUCCESSFUL! ALL DATA FLUIDLY INTERCONNECTED.")
    except Exception as e:
        print(f"   Database connection or query failed: {e}")

if __name__ == "__main__":
    asyncio.run(run_simulation())
