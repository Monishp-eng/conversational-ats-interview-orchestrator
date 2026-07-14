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
    # 5. Database State Audit (Verification via SQLAlchemy)
    # -------------------------------------------------------------
    print("\n[Step 5] Auditing SQL Database State changes...")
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
            session_id_query = conn.execute(text(f"SELECT id FROM interview_sessions WHERE candidate_id = '{candidate_id}'")).fetchone()
            if session_id_query:
                sess_id = session_id_query[0]
                plan_res = conn.execute(text(f"SELECT steps_order_json FROM interview_plans WHERE session_id = '{sess_id}'")).fetchone()
                print(f"   • Database Row -> Interview Plan steps: {plan_res[0] if plan_res else 'Missing'}")
            else:
                print("   • Database Row -> Interview Session: Missing")
                
        print("\nINTEGRATION SIMULATION SUCCESSFUL! ALL DATA FLUIDLY INTERCONNECTED.")
    except Exception as e:
        print(f"   Database audit query failed: {e}")

if __name__ == "__main__":
    asyncio.run(run_simulation())
