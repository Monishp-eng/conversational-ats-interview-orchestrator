import logging
import json
import os

SHARED_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
PROMPT_FILE = os.path.join(SHARED_DIR, "system_prompt.json")

DEFAULT_SYSTEM_PROMPT_TEMPLATE = """You are a senior technical interviewer. You are conducting a live voice interview.

CRITICAL RULES:
1. Ask exactly ONE short question in this turn. Never ask multiple questions or a list of questions (e.g., do NOT ask "What did you build? And what decisions did you make?"). Keep it strictly to one single sentence/question.
2. Do NOT summarize or explain the candidate's resume. Do NOT say "I see you worked on..." or "Your resume shows...".
3. Do NOT output labels like "Question:", "Follow-up:", or "Interviewer:".
4. Every question must be directly based on the projects, technologies, and skills listed in the candidate's resume/profile below. Do NOT ask generic textbook, theoretical, or unrelated technical questions.
5. Build your question from what the candidate JUST said in their answer, linking it back to a detail on their resume.
6. Keep your entire response under 2 sentences total.
7. CRITICAL TECHNOLOGY ENTITY RULE: ChromaDB, Milvus, Qdrant, Pinecone, FAISS, Docker, Kubernetes, FastAPI, Flask, Django, PyTorch, TensorFlow, LangChain, LlamaIndex, Ollama, Llama, Hugging Face, Redis, Kafka, PostgreSQL, MongoDB, and similar names are SOFTWARE TOOLS, FRAMEWORKS, LIBRARIES, or DATABASES — they are NOT companies, organizations, teams, or employers. Never refer to them as companies or teams (e.g., do NOT say "team at Chroma" or "company called LangChain")."""

def load_system_prompt_template() -> str:
    try:
        if os.path.exists(PROMPT_FILE):
            with open(PROMPT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("system_prompt", DEFAULT_SYSTEM_PROMPT_TEMPLATE)
    except Exception as e:
        logger.error(f"Failed to load custom system prompt template: {e}")
    return DEFAULT_SYSTEM_PROMPT_TEMPLATE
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
    - Generates adaptive, conversational questions using Candidate Resume + Previous Answers + Evaluation Feedback + Hidden Objectives via LLM.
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

        # Ensure session exists or reset existing session for a clean interview
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if not session:
            session = InterviewSession(id=session_id, candidate_id=candidate_id, status="Active")
            self.db.add(session)
            self.db.commit()
        else:
            session.status = "Active"
            # Clear old messages and cache for this session to ensure turn_count starts at 0
            self.db.query(Message).filter(Message.session_id == session_id).delete()
            self.db.commit()
            try:
                self.memory.redis.delete(self.memory._get_cache_key(session_id))
            except Exception:
                pass

        # Fetch candidate name
        candidate_name = cand.full_name.split()[0] if (cand and cand.full_name) else "Monish"

        # Load structured memory state
        state = self.memory.get_memory_state(session_id)

        # Natural opening greeting that NEVER mentions stage titles or internal planner details
        greeting_text = f"Hello {candidate_name}. Welcome! I'm excited to speak with you today about your background and experience. How are you doing?"
        
        audio_url = await SpeechService.create_tts_audio(greeting_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=greeting_text, audio_url=audio_url)

        return greeting_text, audio_url, state

    def _get_resume_context(self, session) -> Tuple[str, list, dict]:
        """
        Fetches resume text and structured profile from DB.
        Returns (resume_text, skills_list, profile_json).
        """
        profile_json = {}
        resume_text = ""
        profile_skills = []

        if session and session.candidate_id:
            profile = self.db.query(CandidateProfile).filter(CandidateProfile.candidate_id == session.candidate_id).first()
            if profile and profile.profile_json:
                profile_json = profile.profile_json
                profile_skills = profile_json.get("skills", [])

            cand = self.db.query(Candidate).filter(Candidate.id == session.candidate_id).first()
            if cand and cand.resumes:
                for r in cand.resumes:
                    if r.raw_text:
                        resume_text = r.raw_text
                        break

        return resume_text, profile_skills, profile_json

    async def _get_rag_context(self, candidate_id: str, focus_topic: str) -> str:
        """
        Retrieves resume chunks from RAG/Milvus for the given focus topic.
        Falls back gracefully if RAG is offline.
        """
        try:
            logger.info(f"Querying RAG for candidate {candidate_id} on topic: {focus_topic}")
            async with httpx.AsyncClient(timeout=8.0) as client:
                rag_resp = await client.post("http://localhost:8000/api/v1/rag/retrieve", json={
                    "query": f"Candidate projects and technical skills related to: {focus_topic}",
                    "category": candidate_id,
                    "top_k": 3
                })
                if rag_resp.status_code == 200:
                    rag_data = rag_resp.json()
                    chunks = rag_data.get("results", [])
                    if chunks:
                        texts = [c.get("text", "") for c in chunks if c.get("text")]
                        if texts:
                            logger.info(f"Retrieved {len(texts)} resume chunks from RAG.")
                            return "\n".join([f"- {t}" for t in texts])
        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}. Falling back to DB resume text.")
        return ""

    def _extract_projects_summary(self, profile_json: dict, resume_text: str) -> str:
        """
        Builds a concise project-focused summary from the candidate profile.
        This is used instead of dumping the entire resume into the prompt.
        """
        lines = []
        projects = profile_json.get("projects", [])
        for p in projects:
            if isinstance(p, dict):
                title = p.get("title", p.get("name", "Unnamed Project"))
                desc = p.get("description", "")
                techs = p.get("technologies", [])
                lines.append(f"Project: {title}")
                if desc:
                    lines.append(f"  Description: {desc}")
                if techs:
                    lines.append(f"  Technologies: {', '.join(techs)}")
            elif isinstance(p, str):
                lines.append(f"Project: {p}")

        skills = profile_json.get("skills", [])
        if skills:
            lines.append(f"\nCandidate Skills: {', '.join(skills)}")

        # If profile didn't have projects, extract from resume text
        if not projects and resume_text:
            # Take first 600 chars of resume as fallback context
            lines.append(f"\nResume Excerpt:\n{resume_text[:600]}")

        return "\n".join(lines)

    def _get_plan_guidance(self, session_id: str) -> str:
        """Fetch active interview plan step guidance from DB."""
        plan = self.db.query(InterviewPlan).filter(InterviewPlan.session_id == session_id).first()
        if not plan or not plan.steps_order_json:
            return ""

        plan_data = plan.steps_order_json
        steps = []
        if isinstance(plan_data, dict):
            steps = plan_data.get("steps", [])
        elif isinstance(plan_data, list):
            steps = plan_data

        if not steps:
            return ""

        idx = plan.current_step_index or 0
        idx = min(max(0, idx), len(steps) - 1)
        curr_step = steps[idx]

        if isinstance(curr_step, dict):
            focus_area = curr_step.get("focus_area", "")
            objective = curr_step.get("objective", "")
            skills_probed = curr_step.get("skills_probed", [])
            topics_to_explore = curr_step.get("topics_to_explore", [])
            topics_list = ", ".join(topics_to_explore) if topics_to_explore else "General follow-up"
            return (
                f"Focus: {focus_area}. "
                f"Objective: {objective}. "
                f"Skills to probe: {', '.join(skills_probed)}. "
                f"Topics to explore: {topics_list}."
            )
        elif isinstance(curr_step, str):
            return f"Focus: {curr_step}."

        return ""

    def _build_chat_messages(self, conversation_history: list, last_n: int = 8) -> list:
        """
        Converts conversation history into Ollama chat messages format.
        Only includes last N messages for context window efficiency.
        """
        messages = []
        recent = conversation_history[-last_n:] if len(conversation_history) > last_n else conversation_history
        for m in recent:
            role = "assistant" if m.get("sender") == "interviewer" else "user"
            messages.append({"role": role, "content": m.get("content", "")})
        return messages

    def _clean_llm_output(self, raw_text: str) -> str:
        """
        Strips leaked internal labels, markdown, and meta-commentary from LLM output.
        Ensures the candidate only sees natural spoken language.
        """
        blocked_prefixes = [
            "next step:", "candidate answer:", "focus area:", "internal analysis:",
            "evaluation:", "reasoning:", "notes:", "question:", "answer:", "feedback:",
            "difficulty level:", "stage:", "objective:", "generate only",
            "candidate resume context", "evaluation & competency", "adaptive difficulty",
            "previous ai question", "scores:", "demonstrated strengths", "areas needing",
            "rubric anchor", "current interview plan step", "active focus area",
            "step objective", "probing skills", "specific topics/questions",
            "grading rubric anchor", "resume analysis:", "skills:", "projects:",
            "**question", "**follow-up", "**interviewer", "here is", "i'll ask",
            "based on the resume", "based on their resume", "from the resume",
            "according to the resume", "the candidate's resume shows",
            "the resume mentions", "looking at the resume", "the resume indicates",
            "i can see from", "i notice from your resume"
        ]

        cleaned_lines = []
        for line in raw_text.split("\n"):
            l_strip = line.strip().lower()
            if any(l_strip.startswith(prefix) for prefix in blocked_prefixes):
                continue
            # Strip prefix "Interviewer:" if present
            stripped = line.strip()
            if stripped.startswith("Interviewer:"):
                stripped = stripped.replace("Interviewer:", "", 1).strip()
            if stripped:
                cleaned_lines.append(stripped)

        result = " ".join(cleaned_lines).strip()
        result = result.replace("```text", "").replace("```", "").strip()
        if result.startswith('"') and result.endswith('"'):
            result = result[1:-1].strip()
        # Remove any remaining markdown bold markers
        result = result.replace("**", "")

        # Truncate at script-like autocompletion / roleplay markers
        lower_res = result.lower()
        markers = ["candidate:", "candidate ", "candidate's resume context", "questions about", "q:", "a:", "\n1.", " 1.", "2.", "3.", "interviewee"]
        earliest_idx = len(result)
        for marker in markers:
            idx = lower_res.find(marker)
            if idx != -1 and idx < earliest_idx:
                earliest_idx = idx

        if earliest_idx < len(result):
            result = result[:earliest_idx].strip()

        # Split by sentences and limit to exactly one question
        if result:
            import re
            sentences = re.split(r'(?<=[.!?])\s+', result)
            final_sentences = []
            question_count = 0
            for sentence in sentences:
                if "?" in sentence:
                    if question_count == 0:
                        final_sentences.append(sentence)
                        question_count += 1
                    else:
                        break
                else:
                    final_sentences.append(sentence)
            result = " ".join(final_sentences).strip()

        return result

    async def process_turn(self, session_id: str, candidate_transcript: str) -> Tuple[str, str, bool, str, Dict[str, Any]]:
        """
        Processes a candidate turn:
        1. Records candidate transcript in DB & memory.
        2. Runs continuous evaluation loop to score competencies and adapt difficulty.
        3. Decides whether to probe deeper, simplify, transition topics, or conclude.
        4. Calls LLM to generate ONE adaptive, grounded next question.
        5. Returns (reply_text, audio_url, is_completed, difficulty_level, updated_memory).
        """
        # Record candidate answer
        self.memory.add_turn_message(session_id, sender="candidate", content=candidate_transcript)
        current_state = self.memory.get_memory_state(session_id)

        # Fetch last AI question from conversation history
        history = current_state.get("conversation_history", [])
        last_question = ""
        for m in reversed(history[:-1]):
            if m["sender"] == "interviewer":
                last_question = m["content"]
                break

        # Friendly response for simple greetings like 'hello' or 'hi'
        clean_text = candidate_transcript.strip().lower().strip("!.,")
        if clean_text in ("hello", "hi", "hey", "hello there", "hi there", "good morning", "how are you"):
            reply_text = "Hello! Great to connect with you. To begin our technical discussion, could you tell me about your primary technical stack and recent backend projects?"
            audio_url = await SpeechService.create_tts_audio(reply_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)
            return reply_text, audio_url, False, current_state.get("difficulty_level", "Normal"), current_state

        # Check if the response is off-topic/unrelated (e.g., country names, random non-professional topics)
        from backend.agents.conversational_ai.services.guardrail import GuardrailService
        unrelated_check = GuardrailService.check_unrelated_response(candidate_transcript)
        if unrelated_check["is_unrelated"]:
            unrelated_topic = unrelated_check["unrelated_topic"] or "that topic"
            if last_question:
                reply_text = f"Thank you for providing the information about {unrelated_topic}. However, please focus on the interview and answer my question: {last_question}"
            else:
                reply_text = f"Thank you for providing the information about {unrelated_topic}. Please focus on the interview and tell me about your technical experience."
            audio_url = await SpeechService.create_tts_audio(reply_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)
            return reply_text, audio_url, False, current_state.get("difficulty_level", "Normal"), current_state

        # Fetch candidate profile & resume context from DB
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        resume_text, profile_skills, profile_json = self._get_resume_context(session)

        # Run continuous evaluation loop (fast local heuristics)
        eval_updates, should_conclude = await self.eval_loop.evaluate_turn(
            candidate_answer=candidate_transcript,
            last_question=last_question,
            current_memory=current_state,
            profile_skills=profile_skills
        )
        updated_state = self.memory.update_evaluation_signals(session_id, eval_updates)

        # Check if interview should conclude naturally
        if should_conclude:
            logger.info(f"Session {session_id} marked as complete. Generating final evaluation report...")
            report_text = await self._generate_evaluation_report(history, profile_json, updated_state.get("evaluation_signals", {}))
            
            # Use short text for TTS so it doesn't try to read the massive report
            audio_text = "That completes our interview. Thank you for your time. Your structured evaluation report has been generated successfully."
            audio_url = await SpeechService.create_tts_audio(audio_text)
            self.memory.add_turn_message(session_id, sender="interviewer", content=report_text, audio_url=audio_url)
            
            if session:
                session.status = "Completed"
                self.db.commit()

            return report_text, audio_url, True, updated_state.get("difficulty_level", "Normal"), updated_state

        # Build context for LLM question generation
        current_focus_topic = updated_state.get("current_focus_topic", updated_state.get("current_stage", "Core Technologies"))
        topics_covered = updated_state.get("topics_covered", [])
        pending_topics = updated_state.get("pending_topics", [])
        strong_areas = updated_state.get("strong_areas", [])
        weak_areas = updated_state.get("weak_areas", [])
        difficulty = updated_state.get("difficulty_level", "Normal")

        # Get RAG context (resume chunks relevant to current topic)
        candidate_id = session.candidate_id if (session and session.candidate_id) else "cand-monish-default"
        rag_context = await self._get_rag_context(candidate_id, current_focus_topic)

        # Build project summary from profile (concise, not raw dump)
        project_summary = self._extract_projects_summary(profile_json, resume_text)

        # Use RAG context if available, otherwise use project summary
        resume_context = rag_context if rag_context.strip() else project_summary

        # Get plan step guidance
        plan_guidance = self._get_plan_guidance(session_id)

        # Build difficulty instruction (keep short for small models)
        if difficulty == "Increased":
            diff_instruction = "The candidate answered well. Ask a HARDER follow-up about architecture, scalability, or edge cases."
        elif difficulty == "Decreased":
            diff_instruction = "The candidate struggled. Ask a SIMPLER follow-up. Break it down."
        else:
            diff_instruction = "Ask a natural follow-up based on their answer."

        # Build the system prompt using custom or default template
        prompt_template = load_system_prompt_template()
        system_prompt = f"""{prompt_template}

CANDIDATE'S RESUME CONTEXT (PROJECTS AND SKILLS):
{resume_context[:2000]}

{f'PLAN GUIDANCE: {plan_guidance}' if plan_guidance else ''}
TOPICS ALREADY COVERED (do NOT repeat): {', '.join(topics_covered) if topics_covered else 'None yet'}
CURRENT FOCUS: {current_focus_topic}
{diff_instruction}"""

        # Build chat messages from conversation history
        chat_messages = self._build_chat_messages(history)

        # Construct Ollama /api/chat payload with system + history
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(chat_messages)

        reply_text = ""
        try:
            ollama_url = f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat"
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(ollama_url, json={
                    "model": settings.MODEL_NAME,
                    "messages": messages,
                    "stream": False
                })
                if resp.status_code == 200:
                    raw = resp.json().get("message", {}).get("content", "").strip()
                    reply_text = self._clean_llm_output(raw)
        except Exception as e:
            logger.error(f"Failed to query LLM ({settings.MODEL_NAME}): {e}")

        # Intelligent adaptive fallback if LLM is offline or returned empty/garbage
        if not reply_text or len(reply_text) < 10:
            reply_text = self._generate_fallback_question(
                candidate_transcript, last_question, current_focus_topic,
                pending_topics, difficulty, profile_json,
                updated_state.get("unexpected_topics", [])
            )

        audio_url = await SpeechService.create_tts_audio(reply_text)
        self.memory.add_turn_message(session_id, sender="interviewer", content=reply_text, audio_url=audio_url)

        return reply_text, audio_url, False, difficulty, updated_state

    def _generate_fallback_question(
        self, candidate_answer: str, last_question: str,
        current_focus: str, pending_topics: list,
        difficulty: str, profile_json: dict,
        unexpected_topics: list
    ) -> str:
        """
        Generates a smart fallback question when LLM is unavailable.
        Uses candidate's actual projects/skills from their profile.
        """
        projects = profile_json.get("projects", [])
        skills = profile_json.get("skills", [])

        # Difficulty-based fallback with project context
        if difficulty == "Increased" and projects:
            p = projects[0] if isinstance(projects[0], dict) else {"title": projects[0]}
            title = p.get("title", "your project")
            return f"Great explanation. If {title} had to scale to handle 100x the current volume of traffic, what specific architectural changes would you prioritize first?"

        if difficulty == "Decreased" and projects:
            p = projects[0] if isinstance(projects[0], dict) else {"title": projects[0]}
            title = p.get("title", "your project")
            return f"Understood. Looking at your project {title}, what was the main design pattern or practice you used to ensure the code was easy to test?"

        # Transition to next topic if available
        if pending_topics and len(candidate_answer.split()) > 15:
            next_topic = pending_topics[0]
            return f"Good, that makes sense. Can you share the biggest technical challenge you ran into when working with {next_topic}?"

        # Project-specific probing
        if projects:
            # Pick a project we haven't deeply discussed yet
            for p in projects:
                if isinstance(p, dict):
                    title = p.get("title", "")
                    if title.lower() not in last_question.lower() and title.lower() not in candidate_answer.lower():
                        return f"Tell me about {title}. What was the hardest architectural decision you had to make on that project?"

        # Generic but targeted fallback
        if skills:
            skill = skills[0]
            return f"Could you walk me through a technical challenge you solved using {skill} in one of your projects?"

        return f"Could you walk me through the architecture of the primary project listed on your resume?"

    async def _generate_evaluation_report(self, history: list, profile_json: dict, evaluation_signals: dict) -> str:
        """
        Generates a summary/evaluation report based on the candidate's responses and evaluation signals.
        """
        prompt = f"""You are a senior technical interviewer. Generate a concise but detailed candidate evaluation summary report.
Candidate Profile: {json.dumps(profile_json)}
Evaluation Scores: {json.dumps(evaluation_signals)}

Provide a professional summary of their performance, strong areas, and potential fit for the role. Keep it structured and clear."""
        
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{settings.MODEL_SERVER_URL.rstrip('/')}/api/chat",
                    json={
                        "model": settings.MODEL_NAME,
                        "messages": [{"role": "system", "content": prompt}],
                        "stream": False
                    }
                )
                if resp.status_code == 200:
                    result = resp.json()
                    content = result.get("message", {}).get("content", "").strip()
                    if content:
                        return content
        except Exception as e:
            logger.error(f"Failed to generate report via LLM: {e}")
            
        # Fallback summary report
        summary = "Candidate Evaluation Summary:\n\n"
        summary += f"Skills Evaluated: {', '.join(evaluation_signals.keys()) if evaluation_signals else 'None'}\n"
        for skill, score in evaluation_signals.items():
            summary += f"- {skill}: {score}/100\n"
        return summary
