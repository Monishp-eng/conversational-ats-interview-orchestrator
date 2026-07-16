import os
import sys
import logging

# Add workspace to system path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.agents.conversational_ai.services.orchestrator import InterviewOrchestrator, DEFAULT_CANDIDATE_PROFILE

# Disable verbose requests logs
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("requests").setLevel(logging.WARNING)

def run_cli_interview():
    print("=" * 70)
    print("🎙️  STARTING INTERACTIVE INTERVIEW ORCHESTRATOR (CLI MODE)  🎙️")
    print("=" * 70)
    
    # Allow custom resume input
    profile = DEFAULT_CANDIDATE_PROFILE
    try:
        use_custom = input("\n📝 Would you like to input a custom candidate profile (skills & projects)? (y/n): ").strip().lower()
        if use_custom == 'y':
            skills_input = input("   Enter candidate skills (comma-separated, e.g. Python, Docker, React): ").strip()
            proj_title = input("   Enter your main Project Title: ").strip()
            proj_desc = input("   Enter your Project Description: ").strip()
            proj_techs = input("   Enter technologies used in the project (comma-separated): ").strip()
            
            skills = [s.strip() for s in skills_input.split(",") if s.strip()]
            techs = [t.strip() for t in proj_techs.split(",") if t.strip()]
            
            profile = {
                "skills": skills,
                "projects": [
                    {
                        "title": proj_title,
                        "description": proj_desc,
                        "technologies": techs
                    }
                ]
            }
    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")
        return
        
    print("\n📄 Active Candidate Resume Profile:")
    print(f"   Skills: {', '.join(profile['skills'])}")
    print("   Projects:")
    for project in profile["projects"]:
        print(f"     - {project['title']}: {project['description']} ({', '.join(project['technologies'])})")
    
    # Initialize state
    session_id = "cli-test-session-123"
    candidate_id = "cand-sanjai-001"
    state = InterviewOrchestrator.initialize_session(session_id, candidate_id, profile)
    
    print("\n🤖 Interviewer: Welcome to the interview! Let's get started.")
    
    need_new_question = True
    current_question = ""
    
    while not state.interview_complete:
        if need_new_question:
            current_question = InterviewOrchestrator.generate_next_question(state, profile)
            
        print(f"\n🤖 AI Interviewer [Difficulty Level: {state.current_difficulty}/5] [Skill: {state.current_skill}]:")
        print(f"   👉 \"{current_question}\"")
        
        # Get candidate input
        try:
            candidate_answer = input("\n👤 You: ")
        except (KeyboardInterrupt, EOFError):
            print("\n\nInterview terminated by candidate.")
            break
            
        if not candidate_answer.strip():
            print("⚠️ Please enter a response to continue.")
            need_new_question = False
            continue
            
        # Process answer
        reply, advanced = InterviewOrchestrator.process_candidate_turn(state, candidate_answer)
        
        if reply:
            # Re-check if guardrail returned a reply (warning or skip)
            print(f"\n🤖 AI Interviewer:")
            print(f"   👉 \"{reply}\"")
            
        # Print turn statistics if the question was graded
        if advanced:
            need_new_question = True
            last_idx = len(state.question_history) - 1
            if last_idx >= 0:
                history = state.question_history[last_idx]
                scores = history.get("scores", {})
                if scores:
                    print("\n📊 Answer Evaluation Metrics:")
                    print(f"   - Correctness: {scores.get('correctness', 0.0):.1f}/100")
                    print(f"   - Depth:       {scores.get('depth', 0.0):.1f}/100")
                    print(f"   - Reasoning:   {scores.get('reasoning', 0.0):.1f}/100")
        else:
            # We are asking for clarification, ask the same question again
            need_new_question = False
            print(f"\n⚠️ [Guardrail Warning: Vagueness detected. Count: {state.vagueness_warnings_count}/2]")
            
    print("\n" + "=" * 70)
    print("🏁 Interview process complete. Transcript saved to session.")
    print("=" * 70)

if __name__ == "__main__":
    run_cli_interview()
