import logging
import json
from uuid import uuid4
from typing import Dict, Any, Tuple
import httpx
from sqlalchemy.orm import Session
from backend.agents.conversational_ai.config import settings
from backend.agents.conversational_ai.services.memory_service import MemoryService
from backend.agents.conversational_ai.services.evaluation_loop import ContinuousEvaluationLoop
from backend.agents.conversational_ai.services.speech_service import SpeechService
from backend.shared.models.db_models import InterviewSession, InterviewPlan, CandidateProfile, Candidate

logger = logging.getLogger(__name__)

class InterviewConductorService:
    """
    Master Conductor owning the voice interview session.
    Responsibilities:
    - Knows current internal stage, completed topics, candidate strengths/weaknesses, conversation history, and remaining objectives.
    - Evaluates every turn and decides whether to ask follow-up, probe deeper (increase difficulty), simplify/hints (decrease difficulty), move to next topic, or finish interview.
    - Generates adaptive, conversational questions using Candidate Resume + Previous Answers + Evaluation Feedback + Hidden Objectives via Gemma 3.5 9B.
    - Never exposes internal stages or planner data to the candidate.
    """
    def __init__(self, db: Session):
        self.db = db
        self.memory = MemoryService(db)
        self.eval_loop = ContinuousEvaluationLoop()

    async def start_interview(self, session_id: str, candidate_id: str, job_description_id: str = "JD-SWE-AIML-EMEA-2026") -> Tuple[str, str, Dict[str, Any]]:
        """
        Initializes the interview session, loads resume & hidden planner agenda,
        and returns the natural opening greeting text, audio URL, and memory state.
        """
        # Ensure candidate exists before adding session
        if not candidate_id:
            candidate_id = "cand-monish-default"
        cand = self.db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if not cand:
            cand = Candidate(
                id=candidate_id,
                full_name="Monish P",
                email=f"monish_{candidate_id[:8]}@example.com",
                password_hash="mock_hash_for_screening"
            )
            self.db.add(cand)
            self.db.commit()

        # Ensure session exists or create it
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if not session:
            session = InterviewSession(id=session_id, candidate_id=candidate_id, status="Active")
            self.db.add(session)
            self.db.commit()

        # Fetch candidate name
        candidate_name = cand.full_name.split()[0] if (cand and cand.full_name) else "Monish"

        # Load structured memory state
        state = self.memory.get_memory_state(session_id)

        # Natural opening greeting that NEVER mentions stage titles or internal planner details
        greeting_text = f"Hello {candidate_name}. Welcome! I'm excited to speak with you today about your background and experience. How are you doing?"
        
        audio_url = await SpeechService.create_tts_audio(greeting_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=greeting_text, audio_url=audio_url)

        return greeting_text, audio_url, state

    async def process_turn(self, session_id: str, candidate_transcript: str) -> Tuple[str, str, bool, str, Dict[str, Any]]:
        """
        Processes a candidate turn:
        1. Records candidate transcript in DB & memory.
        2. Runs continuous evaluation loop to score competencies and adapt difficulty.
        3. Decides whether to probe deeper, simplify, transition topics, or conclude.
        4. Calls Gemma to generate ONE adaptive, grounded next question.
        5. Returns (reply_text, audio_url, is_completed, difficulty_level, updated_memory).
        """
        # Record candidate answer
        self.memory.add_turn_message(session_id, sender="candidate", content=candidate_transcript)
        current_state = self.memory.get_memory_state(session_id)

        # Fetch candidate profile & resume context
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        profile_json = {}
        resume_summary = ""
        profile_skills = []
        if session and session.candidate_id:
            profile = self.db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
            if profile and profile.profile_json:
                profile_json = profile.profile_json
                profile_skills = profile_json.get("skills", [])
                resume_summary = json.dumps(profile_json)
            cand = self.db.query(Candidate).filter(Candidate.id == session.candidate_id).first()
            if cand and cand.resumes:
                for r in cand.resumes:
                    if r.raw_text:
                        resume_summary = r.raw_text + "\n\nStructured Profile:\n" + resume_summary
                        break

        # Fetch last AI question
        history = current_state.get("conversation_history", [])
        last_question = ""
        for m in reversed(history[:-1]): # exclude the candidate message just added
            if m["sender"] == "interviewer":
                last_question = m["content"]
                break

        # Run continuous evaluation loop
        eval_updates, should_conclude = await self.eval_loop.evaluate_turn(
            candidate_answer=candidate_transcript,
            last_question=last_question,
            current_memory=current_state,
            profile_skills=profile_skills
        )
        updated_state = self.memory.update_evaluation_signals(session_id, eval_updates)

        # Check if interview should conclude naturally
        if should_conclude:
            conclusion_text = (
                "That covers all the questions I had today. "
                "Thank you for taking the time to speak with me and sharing your detailed insights across your projects and technical skills. "
                "Our team will review your interview and get back to you soon. Have a wonderful day!"
            )
            audio_url = await SpeechService.create_tts_audio(conclusion_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=conclusion_text, audio_url=audio_url)
            
            # Mark session complete
            if session:
                session.status = "Completed"
                self.db.commit()

            return conclusion_text, audio_url, True, updated_state.get("difficulty_level", "Normal"), updated_state

        # Fetch active plan from DB
        plan = self.db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        plan_step_guidance = ""
        
        if plan and plan.steps_order_json:
            plan_data = plan.steps_order_json
            steps = []
            if isinstance(plan_data, dict):
                steps = plan_data.get("steps", [])
            elif isinstance(plan_data, list):
                steps = plan_data
                
            if steps:
                idx = plan.current_step_index or 0
                idx = min(max(0, idx), len(steps) - 1)
                curr_step = steps[idx]
                if isinstance(curr_step, dict):
                    focus_area = curr_step.get("focus_area", "")
                    objective = curr_step.get("objective", "")
                    skills_probed = curr_step.get("skills_probed", [])
                    topics_to_explore = curr_step.get("topics_to_explore", [])
                    rubric_anchor = curr_step.get("rubric_anchor", "")
                    topics_list = "\n".join(["  • " + t for t in topics_to_explore])
                    
                    plan_step_guidance = f"""
CURRENT INTERVIEW PLAN STEP (GUIDE YOUR QUESTION AROUND THIS):
- Active Focus Area: {focus_area}
- Step Objective: {objective}
- Probing Skills: {', '.join(skills_probed)}
- Specific Topics/Questions to Explore:
{topics_list}
- Grading Rubric Anchor: {rubric_anchor}
"""
                elif isinstance(curr_step, str):
                    plan_step_guidance = f"""
CURRENT INTERVIEW PLAN STEP (GUIDE YOUR QUESTION AROUND THIS):
- Active Focus Area / Topic: {curr_step}
"""

        # Build adaptive prompt for Gemma
        current_focus_topic = updated_state.get("current_focus_topic", updated_state.get("current_stage", "Evaluate Projects & Skills"))
        topics_covered = updated_state.get("topics_covered", [])
        pending_topics = updated_state.get("pending_topics", [])
        unexpected_topics = updated_state.get("unexpected_topics", [])
        strong_areas = updated_state.get("strong_areas", [])
        weak_areas = updated_state.get("weak_areas", [])
        difficulty = updated_state.get("difficulty_level", "Normal")
        evaluation_summary = json.dumps(updated_state.get("evaluation_signals", {}))

        # Active Listening & Unexpected Mention Handling
        unexpected_guidance = ""
        if unexpected_topics:
            unexpected_guidance = (
                f"\nCRITICAL ACTIVE LISTENING OPPORTUNITY: The candidate just mentioned unexpected technology/approach: {', '.join(unexpected_topics)}. "
                f"Do NOT ignore this! Actively explore it by asking why they chose {unexpected_topics[-1]} over alternatives (like Pinecone, FAISS, or standard queues) and what trade-offs they encountered."
            )

        # Difficulty specific guidance
        if difficulty == "Increased":
            difficulty_guidance = (
                "The candidate performed excellently on the previous answer! INCREASE DIFFICULTY. "
                "Ask a deeper architectural follow-up, probe scalability (e.g., scaling from 50K to 100M records), "
                "concurrency, failure recovery, rolling updates with zero downtime, or complex system trade-offs based on what they just explained."
            )
        elif difficulty == "Decreased":
            difficulty_guidance = (
                "The candidate struggled or gave a brief answer. DECREASE DIFFICULTY. "
                "Do not embarrass them. Ask a simpler follow-up question, break the complex problem into a smaller conceptual piece, or provide a helpful conceptual hint before moving forward."
            )
        else:
            difficulty_guidance = (
                "Maintain normal conversational difficulty. Ask a natural, highly tailored follow-up question directly "
                "connected to what they just mentioned, or transition smoothly to the next remaining competency."
            )

        # Retrieve context-specific candidate resume chunks from RAG (isolated via candidate_id category)
        candidate_id = session.candidate_id if (session and session.candidate_id) else "cand-monish-default"
        retrieved_chunks_text = ""
        try:
            logger.info(f"Querying RAG for candidate {candidate_id} on topic: {current_focus_topic}")
            async with httpx.AsyncClient(timeout=10.0) as client:
                rag_resp = await client.post("http://localhost:8000/api/v1/rag/retrieve", json={
                    "query": f"Candidate experience, projects, skills, and background regarding: {current_focus_topic}",
                    "category": candidate_id,
                    "top_k": 3
                })
                if rag_resp.status_code == 200:
                    rag_data = rag_resp.json()
                    chunks = rag_data.get("results", [])
                    if chunks:
                        retrieved_chunks_text = "\n".join([f"- {c.get('text')}" for c in chunks if c.get('text')])
                        logger.info(f"Retrieved {len(chunks)} relevant resume chunks from RAG.")
        except Exception as e:
            logger.warning(f"RAG retrieval failed or offline: {e}. Falling back to resume summary.")

        # Fallback to standard summary if RAG returned nothing
        resume_context = retrieved_chunks_text if retrieved_chunks_text.strip() else resume_summary[:1200]

        gemma_prompt = f"""You are an expert AI Interviewer conducting a live, voice-to-voice technical screening interview.
You must behave exactly like a real senior Staff Engineer and engineering leader: natural, attentive, fluid, adaptive, and probing.

CRITICAL BEHAVIORAL RULES:
1. THIS IS NOT A QUESTIONNAIRE. Never ask pre-generated questions one after another or say robotic transitions like "Question 1", "Question 2", or "Now let's move to...". Instead, transition naturally using conversational bridges ("I noticed something interesting in your project...", "Earlier you mentioned...", "Let's dive a little deeper into that.", "Can you expand on what you meant by...", "I'm curious why you chose that approach.", "Suppose the requirements suddenly changed...", "What trade-offs did you consider?").
2. NEVER mention internal stage titles, agenda steps, or rubrics, and never expose interview plans to the candidate.
3. DO NOT IGNORE CANDIDATE RESPONSES. Every single answer must influence your next question. If they mention why they chose a specific DB, framework, or architecture, ask follow-up trade-offs based on what they just said.
4. CONTEXT AWARENESS (NEVER REPEAT):
   - Already Covered Competencies (DO NOT ASK AGAIN): {topics_covered}
   - Currently Discussing Focus Topic: {current_focus_topic}
   - Still Missing / Remaining Competencies: {pending_topics}
5. GENERATE ONLY ONE RESPONSE AT A TIME: Provide brief, natural conversational rapport acknowledging their explanation (1 sentence), followed by exactly ONE high-signal question.
6. Output ONLY the raw spoken text to be synthesized into speech. Do not include markdown codeblocks, labels, or JSON formatting.

Candidate Resume Context (Retrieved Relevant Chunks):
{resume_context}

Evaluation & Competency Summary:
Scores: {evaluation_summary}
Demonstrated Strengths: {', '.join(strong_areas)}
Areas Needing Probe / Weaknesses: {', '.join(weak_areas)}{unexpected_guidance}

Adaptive Difficulty Guidance ({difficulty}):
{difficulty_guidance}
{plan_step_guidance}
Previous AI Question: "{last_question}"
Candidate Answer: "{candidate_transcript}"

Generate ONLY your exact next natural, adaptive, Staff-Engineer level spoken response and question to the candidate:"""

        reply_text = ""
        try:
            ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/generate"
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(ollama_url, json={
                    "model": settings.MODEL_NAME,
                    "prompt": gemma_prompt,
                    "stream": False,
                    "format": "text"
                })
                if resp.status_code == 200:
                    reply_text = resp.json().get("response", "").strip()
        except Exception as e:
            logger.error(f"Failed to query Gemma ({settings.MODEL_NAME}): {e}")

        # Intelligent adaptive fallback engine if remote LLM is busy/unreachable
        if not reply_text:
            unexplored_unexpected = [
                ut for ut in unexpected_topics 
                if ut.lower() not in last_question.lower() and f"over {ut.lower()}" not in candidate_transcript.lower() and f"instead of {ut.lower()}" not in candidate_transcript.lower()
            ]
            
            if unexplored_unexpected and "why did you choose" not in last_question.lower():
                ut = unexplored_unexpected[-1]
                reply_text = f"That's really interesting that you experimented with {ut}. Why did you choose {ut} over other alternatives for that workflow, and what trade-offs did you notice in production?"
            elif difficulty == "Increased":
                reply_text = f"I appreciate the depth of that explanation. Transitioning right into your {current_focus_topic} experience—suppose traffic suddenly spikes 100x and your service layer experiences contention—what specific caching, concurrency, or architectural changes would you make immediately?"
            elif difficulty == "Decreased":
                reply_text = f"That makes sense. Let's break that down into a simpler conceptual piece inside {current_focus_topic}—when you structure your core service layers or data models, what key pattern helps you keep the code clean, reliable, and testable?"
            else:
                # Check if we should transition to the next topic from the agenda
                if pending_topics and len(candidate_transcript.split()) > 20:
                    next_topic = pending_topics[0]
                    reply_text = f"That makes total sense and really highlights your practical understanding of {current_focus_topic}. Transitioning over to another core area from your profile—can you walk me through your hands-on experience with {next_topic} and the biggest architectural challenge you faced there?"
                else:
                    reply_text = f"Can you expand a little more on your architectural approach to {current_focus_topic}? I'm curious what specific trade-offs or edge cases you evaluated before finalizing that design."

        # Clean up any residual markdown quotes or prefixes if Gemma accidentally included them
        reply_text = reply_text.replace("```text", "").replace("```", "").strip()
        if reply_text.startswith('"') and reply_text.endswith('"'):
            reply_text = reply_text[1:-1].strip()

        audio_url = await SpeechService.create_tts_audio(reply_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)

        return reply_text, audio_url, False, difficulty, updated_state
